#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import subprocess
import shutil

def build():
    # 构建可执行文件
    cmd = [
        "py", "-m", "nuitka",
        "--onefile",
        "--windows-console-mode=disable",
        "--output-filename=MirageQR.exe",
        "--enable-plugin=upx", 
        "--lto=yes", 
        "--assume-yes-for-downloads", 
        "--remove-output",
        "--enable-plugin=pyside6",
        "--include-package=MyQR",
        "main.py"
    ]
    
    subprocess.check_call(cmd)
    
    os.makedirs("dist", exist_ok=True)
    if os.path.exists("MirageQR.exe"):
        shutil.move("MirageQR.exe", "dist/MirageQR.exe")

def clean():
    dirs_to_remove = ["main.build", "main.dist", "main.onefile-build"]
    for dir_name in dirs_to_remove:
        if os.path.exists(dir_name):
            shutil.rmtree(dir_name)

def main():
    build()
    clean()
    print("构建完成: dist/MirageQR.exe")

if __name__ == "__main__":
    main()