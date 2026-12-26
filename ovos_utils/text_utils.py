import re
import string
import unicodedata

def camel_case_split(identifier: str) -> str:
    """
    Split a camel case string into words.

    Args:
        identifier (str): The camel case string to split.

    Returns:
        str: A string with words separated by spaces.
    """
    regex = '.+?(?:(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|$)'
    matches = re.finditer(regex, identifier)
    return ' '.join([m.group(0) for m in matches])

def collapse_whitespaces(text: str) -> str:
    """
    Collapse multiple consecutive whitespace characters into a single space.

    Args:
        text (str): The input string.

    Returns:
        str: The string with collapsed whitespace.
    """
    return re.sub(r'\s+', ' ', text)

def rm_parentheses(text: str) -> str:
    """
    Remove text enclosed in parentheses from the given string.

    Args:
        text (str): Input string.

    Returns:
        str: String with parentheses and their contents removed.
    """
    return re.sub(r"\((.*?)\)", "", text).replace("  ", " ")

_PUNCT = frozenset(string.punctuation) - {"{", "}"}


def remove_accents_and_punct(input_str: str) -> str:
    """
    Normalize the input string by removing accents and punctuation (except for '{' and '}').

    Args:
        input_str (str): The input string to be processed.

    Returns:
        str: The processed string with accents and punctuation removed.
    """
    # NFD separates each character from its diacritical marks (category Mn)
    return ''.join([char for char in unicodedata.normalize('NFD', input_str)
                    if char not in _PUNCT and unicodedata.category(char) != 'Mn'])
