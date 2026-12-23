# -*- coding: utf-8 -*-
"""main.py —— 动作秘境版启动入口

运行方式（需要 Python 3.13 + pygame）：
    "C:\\Users\\<用户名>\\AppData\\Local\\Programs\\Python\\Python313\\python.exe" main.py
也可以直接双击桌面项目文件夹里的「启动动作版.bat」。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from game import main

if __name__ == '__main__':
    main()