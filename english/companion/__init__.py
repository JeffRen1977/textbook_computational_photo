"""Companion code package for Mobile Computational Photography (English Edition).

Every module is classified by the textbook chapter(s) and integrated project(s)
that use it. Run any module from the `english/` directory via:

    PYTHONPATH=english python3 -m companion.<module> --output /tmp/out
"""

CHAPTER_MODULES = {
    "ch01": ["foundations.py"],
    "ch02": ["sensor.py", "raw_data.py", "foundations.py"],
    "ch03": ["isp.py", "sensor.py"],
    "ch04": ["control.py"],
    "ch05": ["control.py"],
    "ch06": ["color.py", "isp.py"],
    "ch07": ["evaluation.py"],
    "ch08": ["hdr.py", "registration.py", "motion.py"],
    "ch09": ["burst.py", "registration.py", "motion.py"],
    "ch10": ["depth.py", "registration.py", "data_pack.py"],
    "ch11": ["portrait.py", "isp.py"],
    "ch12": ["video.py", "registration.py", "motion.py"],
    "ch13": ["sr.py", "learning.py", "data_pack.py"],
    "ch14": ["learning.py", "isp.py", "raw_data.py"],
    "ch15": ["replay.py", "project_systems.py"],
    "ch16": ["replay.py"],
    "ch17": ["deployment.py", "native_conversion.py", "native_backend.cpp"],
    "ch18": ["project_core.py", "project_systems.py", "evaluation.py", "data_pack.py"],
}

PROJECT_MODULES = {
    "P01": ["raw_data.py", "sensor.py", "isp.py", "color.py", "evaluation.py"],
    "P02": ["hdr.py", "burst.py", "registration.py", "motion.py", "project_core.py"],
    "P03": ["replay.py", "deployment.py", "native_conversion.py", "native_backend.cpp", "project_systems.py"],
    "P04": ["sr.py", "learning.py", "evaluation.py", "data_pack.py"],
}
