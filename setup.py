from setuptools import setup, find_packages

setup(
    name="swelist",
    version="0.1.13",
    packages=find_packages(),
    package_data={"swelist.vendor": ["*.tar.gz", "*-LICENSE", "README.md"]},
    include_package_data=True,
    install_requires=[
        "typer",
        "rich",
    ],
    extras_require={
        "resume": ["rendercv[full]==2.8", "rendercv-fonts==0.5.1", "typst==0.15.2", "ruamel.yaml==0.19.1"],
        "ai": ["openai>=1.0.0", "pyperclip>=1.9.0"],
    },
    entry_points={
        "console_scripts": [
            "swelist=swelist.main:app",
        ],
    },
    author="Yuan Chen",
    author_email="yuan.chen@sojoai.com",
    description="A CLI tool for job seekers",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    url="https://github.com/chenyuan99/swelist",
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.7",
)
