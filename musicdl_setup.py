from setuptools import setup, find_packages

setup(
    name='musicdl-plus',
    version='1.0.0',
    description='MusicDL+ - 音乐下载 & 在线播放工具 (基于 musicdl 增强版)',
    author='alexmao78',
    url='https://github.com/alexmao78/musicdl',
    packages=find_packages(),
    install_requires=[
        'click>=8.0',
        'rich>=13.0',
        'requests>=2.28',
        'json_repair>=0.30',
        'musicdl>=2.8.1',  # 核心依赖
    ],
    entry_points={
        'console_scripts': [
            'musicdl-plus=musicdl_player:main',
            'musicdl+=musicdl_entry:main',
        ],
    },
    python_requires='>=3.8',
)
