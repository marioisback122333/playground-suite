from setuptools import setup, find_packages

setup(
    name="osint-toolkit",
    version="1.0.0",
    packages=find_packages(),
    py_modules=["cli"],
    entry_points={
        "console_scripts": [
            "osint=cli:main",
            "vibe=cli:main",
        ],
    },
)
