#!/usr/bin/env python3
"""Export all 18 canonical Markdown chapters and the project appendix into one Word document and its PDF.

Run from any directory: python /path/to/book/exports/export.py
No per-chapter DOCX files are produced. A live TOC is updated by LibreOffice.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote
import zipfile

import markdown
from bs4 import BeautifulSoup, NavigableString
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = Path(__file__).resolve().parent
NAME = 'mobile-computational-photography'
# Student-facing project briefs. Completed P02/P03 reports stay companion material.
APPENDIX = ['README.md','p01-explainable-camera.md','p02-burst-imaging.md','p03-camera-ai.md','p04-research.md','evidence-template.md']
APPENDIX_TITLE = 'Appendix A: Integrated Project Briefs'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def field(paragraph, instruction, fallback=''):
    for tag, value in [('begin', None), ('instruction', instruction), ('separate', None), ('text', fallback), ('end', None)]:
        run = OxmlElement('w:r')
        if tag == 'instruction':
            node = OxmlElement('w:instrText'); node.set(qn('xml:space'), 'preserve'); node.text = value
        elif tag == 'text':
            node = OxmlElement('w:t'); node.text = value
        else:
            node = OxmlElement('w:fldChar'); node.set(qn('w:fldCharType'), tag)
        run.append(node); paragraph._p.append(run)


def template(path):
    document = Document()
    section = document.sections[0]
    section.page_width = Inches(8.5); section.page_height = Inches(11)
    section.top_margin = section.bottom_margin = Inches(.7)
    section.left_margin = section.right_margin = Inches(.75)
    section.header_distance = section.footer_distance = Inches(.3)
    normal = document.styles['Normal']; normal.font.name = 'DejaVu Sans'; normal.font.size = Pt(10.5)
    normal.paragraph_format.line_spacing = 1.12; normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.widow_control = True
    for level, size in [(1,19), (2,14), (3,12), (4,11)]:
        s = document.styles[f'Heading {level}']; s.font.name = 'DejaVu Sans'; s.font.size = Pt(size)
        s.font.color.rgb = RGBColor.from_string('183B56'); s.paragraph_format.keep_with_next = True
        s.paragraph_format.space_before = Pt(12); s.paragraph_format.space_after = Pt(7)
    document.styles['Heading 1'].paragraph_format.page_break_before = True
    document.styles['Title'].font.name = 'DejaVu Sans'; document.styles['Title'].font.size = Pt(27)
    document.styles['Caption'].font.name = 'DejaVu Sans'; document.styles['Caption'].font.size = Pt(9)
    document.styles['Caption'].font.color.rgb = RGBColor.from_string('404040')
    for name, size in [('Code Block',8.5), ('Inline Code',9)]:
        from docx.enum.style import WD_STYLE_TYPE
        s = document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH if name=='Code Block' else WD_STYLE_TYPE.CHARACTER)
        s.font.name = 'DejaVu Sans Mono'; s.font.size = Pt(size)
        if name=='Code Block':
            s.paragraph_format.space_after = Pt(0); s.paragraph_format.line_spacing = 1
            s.paragraph_format.keep_with_next = False
    for name in ('List Bullet','List Number'):
        document.styles[name].paragraph_format.space_after = Pt(3)
    header = section.header.paragraphs[0]
    header.add_run('MOBILE COMPUTATIONAL PHOTOGRAPHY · REVIEW DRAFT').font.size = Pt(8)
    footer = section.footer.paragraphs[0]; footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    field(footer, ' PAGE ', '1')
    settings = OxmlElement('w:updateFields'); settings.set(qn('w:val'),'true'); document.settings.element.append(settings)
    document.core_properties.title = 'Mobile Computational Photography'
    document.core_properties.author = 'Textbook editorial project'
    document.core_properties.created = datetime(2026,12,2,tzinfo=timezone.utc)
    document.save(path)


class Exporter:
    def __init__(self, document, work, chapters, appendix=()):
        self.document = document; self.work = work; self.chapters = {p.resolve():i+1 for i,p in enumerate(chapters)}
        # Bookmark name and id for every exported file; appendix files after the first become level-2 sections.
        self.anchors = {p:(f'ch{n:02}',n) for p,n in self.chapters.items()}
        self.anchors.update({p.resolve():('appA' if i==0 else 'appA-'+p.stem,100+i) for i,p in enumerate(appendix)})
        self.shift = {p.resolve():0 if i==0 else 1 for i,p in enumerate(appendix)}
        self.titles = {appendix[0].resolve():APPENDIX_TITLE} if appendix else {}
        self.inputs = {}; self.images = []; self.links = []; self.expected = Counter(); self.units = []
        cache = ROOT/'book/publication/manuscript/inclusion.json'
        self.cache = json.loads(cache.read_text()) if cache.exists() else {'images':{},'records':{}}
        if cache.exists(): self.record(cache)
        self.cached_sources = {i['source']:i for i in self.cache['images'].values() if i['source'].startswith('book/')}
        self.numbering = document.part.numbering_part.element
        abstract_ids=[int(n.get(qn('w:abstractNumId'))) for n in self.numbering.findall(qn('w:abstractNum'))]
        self.abstract_id=max(abstract_ids,default=-1)+1
        abstract=OxmlElement('w:abstractNum');abstract.set(qn('w:abstractNumId'),str(self.abstract_id))
        level=OxmlElement('w:lvl');level.set(qn('w:ilvl'),'0')
        for tag,value in [('start','1'),('numFmt','decimal'),('lvlText','%1.'),('lvlJc','left')]:
            item=OxmlElement('w:'+tag);item.set(qn('w:val'),value);level.append(item)
        abstract.append(level)
        first_num=self.numbering.find(qn('w:num'))
        if first_num is not None:self.numbering.insert(list(self.numbering).index(first_num),abstract)
        else:self.numbering.append(abstract)

    def new_list(self, start=1):
        ids=[int(n.get(qn('w:numId'))) for n in self.numbering.findall(qn('w:num'))]
        identity=max(ids,default=0)+1
        num=OxmlElement('w:num');num.set(qn('w:numId'),str(identity))
        abstract=OxmlElement('w:abstractNumId');abstract.set(qn('w:val'),str(self.abstract_id));num.append(abstract)
        override=OxmlElement('w:lvlOverride');override.set(qn('w:ilvl'),'0')
        value=OxmlElement('w:startOverride');value.set(qn('w:val'),str(start));override.append(value);num.append(override)
        self.numbering.append(num)
        return identity

    def record(self, path):
        self.inputs[str(path.relative_to(ROOT))] = sha(path)

    def asset(self, src, source):
        original = (source.parent/unquote(src)).resolve()
        if not original.is_file(): raise ValueError(f'Missing figure: {source}: {src}')
        self.record(original)
        if original.suffix.lower() != '.svg': return original
        key = str(original.relative_to(ROOT)); cached = self.cached_sources.get(key)
        if cached and self.cache['records'][key]['sha256'] == sha(original):
            raster = ROOT/cached['path']
            if sha(raster) == self.cache['records'][cached['path']]['sha256']:
                self.record(raster); return raster
        import cairosvg
        dest = self.work/('svg-'+sha(original)+'.png')
        cairosvg.svg2png(url=str(original),write_to=str(dest),scale=2)
        return dest

    def prepare(self, source):
        text = source.read_text(); self.record(source)
        for m in re.finditer(r'```([^\n]*)\n(.*?)```',text,re.S):
            if m[1].strip()!='mermaid': self.expected['code_lines'] += len(m[2].rstrip('\n').splitlines())
        text = re.sub(r'<!--.*?-->','',text,flags=re.S)
        def graph(m):
            sys.path.insert(0,str(ROOT/'book/tools'))
            from build_manuscript import diagram
            dest = self.work/('diagram-'+hashlib.sha256(m[1].encode()).hexdigest()+'.png')
            alt = diagram(m[1],dest); self.expected['diagrams'] += 1
            from html import escape
            return '<img src="'+str(dest)+'" alt="'+escape(alt,quote=True)+'" class="block-image" />'
        text = re.sub(r'```mermaid\n(.*?)```',graph,text,flags=re.S)
        def math(m):
            from matplotlib.mathtext import math_to_image
            dest = self.work/('math-'+hashlib.sha256(m[1].encode()).hexdigest()+'.png')
            if not dest.exists(): math_to_image('$'+m[1].replace(r'\lvert','|').replace(r'\rvert','|')+'$',dest,dpi=200,format='png',color='black')
            self.expected['inline_tex'] += 1
            from html import escape
            return '<img src="'+str(dest)+'" alt="'+escape(m[1],quote=True)+'" class="inline-math" />'
        # Protect ordinary fenced code from interpreting inline math delimiters.
        parts = re.split(r'(```.*?```)',text,flags=re.S)
        text = ''.join(part if i%2 else re.sub(r'\$`([^`\n]+)`\$',math,part) for i,part in enumerate(parts))
        soup = BeautifulSoup(markdown.markdown(text,extensions=['tables','fenced_code']),'html.parser')
        self.expected['tables'] += len(soup.find_all('table'))
        self.expected['ordered_lists'] += len(soup.find_all('ol'))
        self.expected['images'] += len(soup.find_all('img'))
        return soup

    def picture(self, paragraph, node, source, max_width=504):
        src = node['src']; alt = node.get('alt','').strip()
        if not alt: raise ValueError('Figure/equation lacks description: '+src)
        asset = Path(src) if Path(src).is_absolute() and Path(src).parent==self.work else self.asset(src,source)
        w,h = Image.open(asset).size
        inline = 'inline-math' in node.get('class',[]) or 'inline-' in Path(src).name
        run = paragraph.add_run()
        if inline:
            height = min(18,float(node.get('height',16))*.75)
            width = min(max_width,height*w/h); height = width*h/w
        elif alt.startswith('Equation'):
            # Cached SVGs are rasterized at2x; keep their original CSS display size.
            native_width = w/2 if Path(src).suffix.lower()=='.svg' else w
            width = min(max_width,float(node.get('width',native_width))*.75); height = width*h/w
        else:
            width = min(max_width,w*72/160); height = width*h/w
        if height>490: width*=490/height; height=490
        picture=run.add_picture(str(asset),width=Pt(width),height=Pt(height))
        picture._inline.docPr.set('descr',alt)
        self.images.append({'source':str(source.relative_to(ROOT)),'description':alt,'sha256':sha(asset),'inline':inline})

    def hyperlink(self, paragraph, node, source):
        href = node.get('href',''); target,_,fragment=href.partition('#')
        text = node.get_text()
        link = OxmlElement('w:hyperlink')
        if href.startswith(('http://','https://','mailto:')):
            link.set(qn('r:id'),paragraph.part.relate_to(href,RT.HYPERLINK,is_external=True)); kind='external'
        else:
            path = (source.parent/unquote(target)).resolve() if target else source.resolve()
            if path in self.anchors and not fragment:
                link.set(qn('w:anchor'),self.anchors[path][0]); kind='chapter bookmark' if path in self.chapters else 'appendix bookmark'
            else:
                if target and not path.exists(): raise ValueError(f'Missing link: {source}: {href}')
                kind = 'separate instructor material' if any(p in path.parts for p in ('teacher','instructor','editorial')) else 'separate companion material'
                paragraph.add_run(text+' ('+kind+')'); self.links.append({'source':str(source.relative_to(ROOT)),'href':href,'disposition':kind}); return
        run=OxmlElement('w:r'); props=OxmlElement('w:rPr'); style=OxmlElement('w:rStyle'); style.set(qn('w:val'),'Hyperlink'); props.append(style);run.append(props)
        value=OxmlElement('w:t'); value.text=text;run.append(value);link.append(run);paragraph._p.append(link)
        self.links.append({'source':str(source.relative_to(ROOT)),'href':href,'disposition':kind})

    def inline(self, paragraph, node, source, bold=False, italic=False, code=False, max_width=504):
        if isinstance(node,NavigableString):
            # HTML formatting whitespace is not a paragraph break.
            value=re.sub(r'\s+',' ',str(node)); run=paragraph.add_run(value)
            run.bold=bold;run.italic=italic
            if code: run.style='Inline Code'
            return
        if node.name=='img': self.picture(paragraph,node,source,max_width);return
        if node.name=='a': self.hyperlink(paragraph,node,source);return
        if node.name=='br': paragraph.add_run().add_break();return
        for child in node.children:
            self.inline(paragraph,child,source,bold or node.name in ('strong','b'),italic or node.name in ('em','i'),code or node.name=='code',max_width)

    def blocks(self, parent, nodes, source, depth=0):
        for node in nodes:
            if isinstance(node,NavigableString):
                if str(node).strip(): self.inline(parent.add_paragraph(),node,source)
                continue
            tag=node.name
            if re.fullmatch(r'h[1-6]',tag):
                path=source.resolve(); level=int(tag[1])+self.shift.get(path,0)
                p=parent.add_paragraph(style=f'Heading {min(level,4)}')
                if tag=='h1' and path in self.titles: p.add_run(self.titles[path])
                else: self.inline(p,node,source)
                if tag=='h1':
                    name,n=self.anchors[path]; start=OxmlElement('w:bookmarkStart');start.set(qn('w:id'),str(n));start.set(qn('w:name'),name)
                    end=OxmlElement('w:bookmarkEnd');end.set(qn('w:id'),str(n));p._p.insert(0,start);p._p.append(end)
                    unit={'chapter':self.chapters[path]} if path in self.chapters else {'appendix':'A'}
                    self.units.append({**unit,'source':str(source.relative_to(ROOT)),'title':p.text,'level':level,'sha256':sha(source)})
            elif tag=='pre':
                for raw in node.get_text().rstrip('\n').splitlines():
                    p=parent.add_paragraph(style='Code Block');p.add_run(raw or ' ')
                parent.add_paragraph().paragraph_format.space_after=Pt(3)
            elif tag in ('ul','ol'):
                list_id=self.new_list(int(node.get('start',1))) if tag=='ol' else None
                for item in node.find_all('li',recursive=False):
                    p=parent.add_paragraph(style='List Number' if tag=='ol' else 'List Bullet');p.paragraph_format.left_indent=Inches(.25+.2*depth)
                    if list_id is not None:
                        p.paragraph_format.first_line_indent=Inches(-.18)
                        numbering=p._p.get_or_add_pPr().get_or_add_numPr()
                        numbering.get_or_add_ilvl().val=0;numbering.get_or_add_numId().val=list_id
                    for child in item.children:
                        if getattr(child,'name',None) in ('ul','ol'): self.blocks(parent,[child],source,depth+1)
                        else:self.inline(p,child,source)
            elif tag=='table':
                rows=node.find_all('tr'); columns=max(len(r.find_all(['td','th'],recursive=False)) for r in rows)
                table=parent.add_table(rows=0,cols=columns);table.style='Table Grid';table.autofit=False
                for col in table.columns: col.width=Inches(7/columns)
                for row in rows:
                    cells=table.add_row().cells
                    if row.find('th'):
                        repeat=OxmlElement('w:tblHeader');table.rows[-1]._tr.get_or_add_trPr().append(repeat)
                    for cell,content in zip(cells,row.find_all(['td','th'],recursive=False)):
                        cell.width=Inches(7/columns);p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(4);p.paragraph_format.space_before=Pt(4)
                        self.inline(p,content,source,bold=content.name=='th',max_width=504/columns-14)
                        for run in p.runs:run.font.size=Pt(9)
                parent.add_paragraph().paragraph_format.space_after=Pt(2)
            elif tag=='p':
                p=parent.add_paragraph(); self.inline(p,node,source)
                text=node.get_text().strip()
                if text.startswith(('Figure ','Table ')) and node.find('em'):p.style='Caption'
                if node.find('img') and not text: p.paragraph_format.keep_with_next=True
            elif tag=='hr': parent.add_paragraph('—')
            elif tag=='img': self.picture(parent.add_paragraph(),node,source)
            else:self.blocks(parent,node.children,source,depth)


def verify(docx, pdf, units, expected):
    from lxml import etree
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','wp':'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'}
    with zipfile.ZipFile(docx) as z:
        bad=z.testzip()
        if bad:raise ValueError('Corrupt DOCX part: '+bad)
        tree=etree.fromstring(z.read('word/document.xml'))
        body=tree.find('w:body',ns)
        paragraphs=body.findall('w:p',ns)
        titles=[];sections=[]
        for p in paragraphs:
            style=p.find('w:pPr/w:pStyle',ns)
            if style is not None and style.get(qn('w:val'))=='Heading1':titles.append(''.join(p.itertext()))
            if style is not None and style.get(qn('w:val'))=='Heading2':sections.append(''.join(p.itertext()))
        top=[u for u in units if u.get('level',1)==1]
        if len(titles)!=len(top) or sum('chapter' in u for u in top)!=18:raise ValueError(f'Expected18 chapter headings plus appendices, found{len(titles)}')
        for unit,title in zip(top,titles):
            if unit['title'] not in title:raise ValueError('Chapter order/heading mismatch')
        for unit in units:
            if unit.get('level')==2 and not any(unit['title'] in t for t in sections):raise ValueError('Missing appendix section: '+unit['title'])
        code_paragraphs=tree.xpath('//w:body/w:p[w:pPr/w:pStyle/@w:val="CodeBlock"]',namespaces=ns)
        actual_code=[''.join(p.xpath('.//w:t/text()',namespaces=ns)) for p in code_paragraphs]
        expected_code=[]
        for unit in units:
            source=(ROOT/unit['source']).read_text()
            for block in re.finditer(r'```([^\n]*)\n(.*?)```',source,re.S):
                if block[1].strip()!='mermaid':expected_code.extend(line or ' ' for line in block[2].rstrip('\n').splitlines())
        if actual_code!=expected_code or len(actual_code)!=expected['code_lines']:raise ValueError('Code text/indentation differs from Markdown')
        words=' '.join(tree.xpath('//w:t/text()',namespaces=ns))
        for n in range(1,19):
            for i in range(1,14):
                if f'Worked example {n}-{i}:' not in words:raise ValueError(f'Missing example{n}-{i}')
        list_ids=set(tree.xpath('//w:body/w:p[w:pPr/w:pStyle/@w:val="ListNumber"]/w:pPr/w:numPr/w:numId/@w:val',namespaces=ns))
        numbering=etree.fromstring(z.read('word/numbering.xml'))
        # Writer may use multiple numIds within one list; its explicit restart
        # overrides, rather than the number of IDs, identify the list starts.
        restart_ids=set(numbering.xpath('w:num[w:lvlOverride/w:startOverride/@w:val="1"]/@w:numId',namespaces=ns))
        restarts=len(restart_ids & list_ids)
        if restarts!=expected['ordered_lists']:raise ValueError(f'Expected{expected["ordered_lists"]} list restarts, found{restarts}')
        pictures=tree.xpath('//wp:docPr',namespaces=ns)
        if len(pictures)!=expected['images'] or not all(p.get('descr') for p in pictures):raise ValueError('Embedded picture count/descriptions differ')
        tables=len(body.findall('w:tbl',ns))
        if tables!=expected['tables']:raise ValueError('Table count differs')
        if 'flowchart LR' in words or 'flowchart TD' in words:raise ValueError('Raw Mermaid leaked')
        if 'def mean_filter(values, radius)' in words:raise ValueError('Complete instructor reference leaked')
        if not tree.xpath('//w:instrText[contains(text(),"TOC")]',namespaces=ns):raise ValueError('Live contents field missing')
        bookmarks=set(tree.xpath('//w:bookmarkStart/@w:name',namespaces=ns))
        anchors=set(tree.xpath('//w:hyperlink/@w:anchor',namespaces=ns))
        if anchors-bookmarks:raise ValueError('Unresolved Word bookmarks: '+str(anchors-bookmarks))
    info=subprocess.check_output(['pdfinfo',str(pdf)],text=True)
    pages=int(re.search(r'^Pages:\s+(\d+)',info,re.M)[1])
    with tempfile.TemporaryDirectory(prefix='book-word-check-') as tmp:
        path=Path(tmp)/'text.txt';subprocess.run(['pdftotext','-layout',str(pdf),str(path)],check=True)
        text=path.read_text()
        for n in range(1,19):
            if f'Worked example {n}-13:' not in text:raise ValueError(f'Device example{n}-13 absent PDF')
        if not re.search(r'Chapter 01.*?\d+\s*$',text,re.M):raise ValueError('Contents page numbers were not populated')
        bounds=Path(tmp)/'bounds.xhtml';subprocess.run(['pdftotext','-bbox',str(pdf),str(bounds)],check=True)
        pdf_ns={'x':'http://www.w3.org/1999/xhtml'};bounds_tree=etree.parse(str(bounds))
        for page in bounds_tree.xpath('//x:page',namespaces=pdf_ns):
            for word in page.xpath('x:word',namespaces=pdf_ns):
                if float(word.get('xMin'))<45 or float(word.get('xMax'))>567 or float(word.get('yMin'))<18 or float(word.get('yMax'))>775:
                    raise ValueError('PDF text outside page bounds: '+str(word.text))
    return {'chapters':18,'appendices':[u['title'] for u in units if 'appendix' in u and u.get('level')==1],'appendix_sections':sum('appendix' in u and u.get('level')==2 for u in units),'worked_examples':234,'embedded_pictures':len(pictures),'tables':tables,'pdf_pages':pages,
            'contents':'live field with rendered page numbers','instructor_solution_separation':'passed','code_lines_preserved':len(actual_code),'independent_ordered_lists':restarts,'pdf_text_bounds_violations':0,
            'pdf_renderer':'LibreOffice Writer from combined DOCX','word_application_inspection':'not performed; LibreOffice rendering inspected',
            'equations':'rendered images with descriptions; not editable Office Math'}


def run(output, reference, libreoffice, uno_python):
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    if not reference.exists(): template(reference)
    sources=sorted((ROOT/'book/chapters-en').glob('ch[0-9][0-9]-*.md'))
    if len(sources)!=18 or [int(p.name[2:4]) for p in sources]!=list(range(1,19)):raise ValueError('Expected18 ordered chapters')
    appendix=[ROOT/'book/projects'/name for name in APPENDIX]
    if not all(p.is_file() for p in appendix):raise ValueError('Missing project appendix source')
    with tempfile.TemporaryDirectory(prefix='book-word-export-') as tmp:
        work=Path(tmp);document=Document(reference)
        for child in list(document.element.body):
            if child.tag!=qn('w:sectPr'):document.element.body.remove(child)
        document.add_paragraph('Mobile Computational Photography',style='Title')
        document.add_paragraph('Principles, Algorithms, and Mobile Imaging Practice',style='Subtitle')
        document.add_paragraph('Combined English manuscript · 18 chapters and project appendix · local review draft')
        document.add_paragraph('Independent technical review, student trials and publication acceptance remain pending.')
        document.add_page_break();document.add_paragraph('Contents',style='Title')
        field(document.add_paragraph(),' TOC \\o "1-2" \\h \\z \\u ','Contents will be updated during export.')
        builder=Exporter(document,work,sources,appendix)
        for n,source in enumerate(sources,1):
            print(f'Preparing chapter {n:02}/18: {source.name}',flush=True)
            builder.blocks(document,builder.prepare(source).children,source)
        for source in appendix:
            print(f'Preparing appendix A: {source.name}',flush=True)
            builder.blocks(document,builder.prepare(source).children,source)
        draft=work/'draft.docx';document.save(draft)
        print('Updating Word contents and rendering combined PDF with LibreOffice…',flush=True)
        final_docx=work/(NAME+'.docx');final_pdf=work/(NAME+'.pdf')
        command=[uno_python,str(DEFAULT/'_libreoffice.py'),'--source',str(draft),'--docx',str(final_docx),'--pdf',str(final_pdf),'--work',str(work),'--libreoffice',libreoffice]
        result=subprocess.run(command,capture_output=True,text=True,timeout=300)
        if result.returncode or not final_docx.is_file() or not final_pdf.is_file():
            log=work/'libreoffice.log';raise RuntimeError(result.stdout+result.stderr+(log.read_text() if log.exists() else ''))
        print(result.stdout.strip(),flush=True)
        checked=verify(final_docx,final_pdf,builder.units,builder.expected)
        tools={n:importlib.metadata.version(n) for n in ['python-docx','Markdown','beautifulsoup4','Pillow','matplotlib']}
        tools['python']=sys.version;tools['libreoffice']=subprocess.check_output([libreoffice,'--version'],text=True,env={**os.environ,'GSETTINGS_BACKEND':'memory'}).strip()
        tools['fonts']={font:subprocess.check_output(['fc-match','-f','%{family}: %{file}',font],text=True) for font in ['DejaVu Sans','DejaVu Sans Mono']}
        record={'schema':'combined-word-export-v1','scope':'18 canonical student chapters and the project-brief appendix; one DOCX and PDF only','source_chapters':builder.units,'inputs':builder.inputs,
                'scripts':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),DEFAULT/'_libreoffice.py',ROOT/'book/tools/build_manuscript.py']},
                'template':{'path':str(reference),'sha256':sha(reference)},'tools':tools,'expected_content':dict(builder.expected),
                'verification':checked,'images':builder.images,'links':builder.links,
                'outputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in [final_docx,final_pdf]},
                'limitations':'Local export verification; Microsoft Word application inspection, independent editorial review and physical proof pending. No byte-identical Office conversion claim.'}
        for p in [final_docx,final_pdf]:shutil.copy2(p,output/p.name)
        (output/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
        print(json.dumps(checked,indent=2),flush=True)
        print('Saved '+str(output/final_docx.name)+' and '+str(output/final_pdf.name),flush=True)


def check(output):
    record=json.loads((output/'manifest.json').read_text())
    for name,digest in {**record['inputs'],**record['scripts']}.items():
        if sha(ROOT/name)!=digest:raise ValueError('Input changed since export: '+name)
    if sha(Path(record['template']['path']))!=record['template']['sha256']:raise ValueError('Word template changed')
    for name,info in record['outputs'].items():
        if sha(output/name)!=info['sha256']:raise ValueError('Export changed: '+name)
    report=verify(output/(NAME+'.docx'),output/(NAME+'.pdf'),record['source_chapters'],record['expected_content'])
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT)
    parser.add_argument('--template',type=Path,default=DEFAULT/'reference.docx')
    parser.add_argument('--libreoffice',default=shutil.which('libreoffice'))
    parser.add_argument('--uno-python',default='/usr/bin/python3')
    parser.add_argument('--check',action='store_true',help='Verify existing outputs and current input hashes without rebuilding')
    args=parser.parse_args()
    if args.check:check(args.output.resolve())
    else:
        if not args.libreoffice:parser.error('LibreOffice Writer is required')
        run(args.output,args.template.resolve(),args.libreoffice,args.uno_python)
