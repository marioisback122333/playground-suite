from setuptools import setup, find_packages

setup(
    name="bypass-link-bot",
    version="1.0.0",
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "bypass-link-bot=bypass_link_bot.cli:main",
            "bypass-bot=bypass_link_bot.bot:run_bot",
        ],
    },
)
