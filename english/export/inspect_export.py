"""Render sampled combined-PDF pages into a contact sheet and detailed proofs."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
from PIL import Image, ImageDraw


def inspect(root):
    report = json.loads((root/'manifest.json').read_text())
    count = report['verification']['pdf_pages']
    pdf = root/'mobile-computational-photography.pdf'
    output = root/'inspection'; output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='word-book-proof-') as tmp:
        work = Path(tmp)
        subprocess.run(['pdftotext','-layout',str(pdf),str(work/'text.txt')],check=True)
        pages = (work/'text.txt').read_text().split('\f')
        # The live TOC contains chapter names with page numbers; body headings
        # begin new pages and precede opening prose, not dotted TOC entries.
        starts = {}
        for n,page in enumerate(pages,1):
            for match in re.finditer(r'^Chapter (\d\d):[^\n]*$',page,re.M):
                line = match[0]
                if not re.search(r'\.{2,}|\s{2,}\d+\s*$',line):
                    starts.setdefault(match[1],n)
        assert set(starts) == {f'{n:02}' for n in range(1,19)}, starts
        features = {'contents':2}
        for label,needle in [('diagram','Figure 1-1 Three imaging objectives'),
                             ('equation','When the object is very far away'),
                             ('training_figure','Figure L14-RAW.'),
                             ('java_code','Image image = reader.acquireNextImage();')]:
            found = next((n for n,p in enumerate(pages,1) if needle in p and n>=starts['01']),None)
            assert found, label
            features[label] = found
        selected = sorted(set([1,2,count]+list(starts.values())+
                              [min(n+1,count) for n in starts.values()]+list(features.values())))
        files = []
        for n in selected:
            dest = work/f'page-{n:03}'
            subprocess.run(['pdftoppm','-f',str(n),'-l',str(n),'-r','70','-png','-singlefile',str(pdf),str(dest)],check=True,capture_output=True)
            files.append(dest.with_suffix('.png'))
        sheet = Image.new('RGB',(1020,350*((len(files)+3)//4)),'white')
        for i,p in enumerate(files):
            im = Image.open(p).convert('RGB'); im.thumbnail((245,325))
            sheet.paste(im,((i%4)*255+5,(i//4)*350+5))
            ImageDraw.Draw(sheet).text(((i%4)*255+5,(i//4)*350+330),p.stem,fill='black')
        sheet.save(output/'contact.png')
        for label,n in features.items():
            dest = output/label
            subprocess.run(['pdftoppm','-f',str(n),'-l',str(n),'-r','120','-png','-singlefile',str(pdf),str(dest)],check=True,capture_output=True)
        (output/'report.json').write_text(json.dumps({'source':'mobile-computational-photography.pdf',
            'source_sha256':report['outputs']['mobile-computational-photography.pdf']['sha256'],
            'pages':count,'chapter_start_pages':starts,'sampled_pages':selected,'detail_pages':features,
            'scope':'sampled digital render review; Microsoft Word application and physical proof not performed'},indent=2)+'\n')
        print(f'Rendered {len(selected)} representative pages and {len(features)} detail pages')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    inspect(parser.parse_args().root.resolve())
