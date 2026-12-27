"""The parsers, each giving a file's pages. They run only inside the reading child."""


class Unreadable(Exception):
    """The file can't be read. The words reach whoever added it, so they never quote it."""
