import os
import random
import re
import string
import warnings
from os.path import join
from pathlib import Path
from typing import Optional

from ovos_spec_tools import expand

from ovos_utils.file_utils import resolve_resource_file
from ovos_utils.lang import translate_word
from ovos_utils.log import LOG, deprecated, log_deprecation
from ovos_utils.version import VERSION_MAJOR

_FORMATTER = string.Formatter()


def _pick_marker(template: str) -> str:
    """Return a single non-whitespace, non-grammar character absent from *template*."""
    if "\x00" not in template:
        return "\x00"
    for codepoint in range(0xE000, 0xF900):
        char = chr(codepoint)
        if char not in template:
            return char
    for codepoint in range(0xF0000, 0xFFFFE):
        char = chr(codepoint)
        if char not in template:
            return char
    raise ValueError("Unable to find an unused placeholder marker for template")


def _substitute_placeholders(
    template: str, context: dict
) -> tuple[str, list[str], str]:
    """Format *template* with *context*, replacing slot values with safe tokens.

    Each formatted slot value is captured in a list and replaced in the
    returned string by ``<marker><index><marker>`` so that
    ``ovos_spec_tools.expand`` never parses metacharacters or whitespace
    inside slot values as template syntax. Missing slots raise ``KeyError``,
    matching ``template.format(**context)``.
    """
    marker = ""
    parts: list[str] = []
    values: list[str] = []
    auto_arg_index = 0

    for literal_text, field_name, format_spec, conversion in _FORMATTER.parse(
        template
    ):
        if literal_text:
            parts.append(literal_text)
        if field_name is not None:
            if field_name == "":
                if auto_arg_index is False:
                    raise ValueError(
                        "cannot switch from manual field specification "
                        "to automatic field numbering"
                    )
                field_name = str(auto_arg_index)
                auto_arg_index += 1
            elif field_name.isdigit():
                if auto_arg_index:
                    raise ValueError(
                        "cannot switch from manual field specification "
                        "to automatic field numbering"
                    )
                auto_arg_index = False

            obj, _ = _FORMATTER.get_field(field_name, (), context)
            obj = _FORMATTER.convert_field(obj, conversion)
            if format_spec:
                format_spec = _FORMATTER.vformat(format_spec, (), context)
            rendered = _FORMATTER.format_field(obj, format_spec)
            if not marker:
                marker = _pick_marker(template)
            parts.append(f"{marker}{len(values)}{marker}")
            values.append(rendered)

    return "".join(parts), values, marker


class MustacheDialogRenderer:
    """A dialog template renderer based on the mustache templating language."""

    @deprecated("use the OVOS-INTENT-2 §4.2 dialog renderer in "
                "'ovos_spec_tools' ('render' / 'DialogRenderer')",
                f"{VERSION_MAJOR + 1}.0.0")
    def __init__(self):
        warnings.warn(
            "MustacheDialogRenderer is deprecated; use the OVOS-INTENT-2 §4.2 "
            "dialog renderer in 'ovos_spec_tools' ('render' / "
            "'DialogRenderer')",
            DeprecationWarning, stacklevel=3)
        self.templates = {}
        self.recent_phrases = []

        # TODO magic numbers are bad!
        self.max_recent_phrases = 3
        # We cycle through lines in .dialog files to keep Mycroft from
        # repeating the same phrase over and over. However, if a .dialog
        # file only contains a few entries, this can cause it to loop.
        #
        # This offset will override max_recent_phrases on very short .dialog
        # files. With the offset at 2, .dialog files with 3 or more lines will
        # be managed to avoid repetition, but .dialog files with only 1 or 2
        # lines will be unaffected. Dialog should never get stuck in a loop.
        self.loop_prevention_offset = 2

    def load_template_file(self, template_name, filename):
        """Load a template by file name into the templates cache.

        Args:
            template_name (str): a unique identifier for a group of templates
            filename (str): a fully qualified filename of a mustache template.
        """
        with open(filename, 'r', encoding='utf8') as f:
            for line in f:
                template_text = line.strip()
                # Skip all lines starting with '#' and all empty lines
                if (not template_text.startswith('#') and
                        template_text != ''):
                    if template_name not in self.templates:
                        self.templates[template_name] = []

                    # convert to standard python format string syntax. From
                    # double (or more) '{' followed by any number of
                    # whitespace followed by actual key followed by any number
                    # of whitespace followed by double (or more) '}'
                    template_text = re.sub(r'\{\{+\s*(.*?)\s*\}\}+', r'{\1}',
                                           template_text)

                    self.templates[template_name].append(template_text)

    def render(self, template_name, context=None, index=None):
        """
        Given a template name, pick a template and render it using the context.
        If no matching template exists use template_name as template.

        Tries not to let Mycroft say exactly the same thing twice in a row.

        Args:
            template_name (str): the name of a template group.
            context (dict): dictionary representing values to be rendered
            index (int): optional, the specific index in the collection of
                templates

        Returns:
            str: the rendered string
        """
        context = context or {}
        if template_name not in self.templates:
            # When not found, return the name itself as the dialog
            # This allows things like render("record.not.found") to either
            # find a translation file "record.not.found.dialog" or return
            # "record not found" literal.
            return template_name.replace('.', ' ')

        # Get the .dialog file's contents, minus any which have been spoken
        # recently.
        template_functions = self.templates.get(template_name)

        if index is None:
            fresh = ([t for t in template_functions
                      if t not in self.recent_phrases] or template_functions)

            def pools():
                yield fresh
                yield [t for t in template_functions if t not in fresh]

            pick = random.choice
        else:
            start = index % len(template_functions)
            rotation = template_functions[start:] + template_functions[:start]

            def pools():
                yield rotation

            def pick(pool):
                return pool[0]

        # Format each slot in line with matching values from context, keeping
        # slot values behind safe placeholders until after template expansion
        # so metacharacters inside slot values are never parsed as template
        # syntax. A line that needs a value the context lacks is dropped; the
        # call fails only when every line fails.
        error = None
        for pool in pools():
            pool = list(pool)
            while pool:
                template = pick(pool)
                try:
                    line, values, marker = _substitute_placeholders(
                        template, context
                    )
                except KeyError as e:
                    LOG.warning(f"Dropping dialog line of '{template_name}' "
                                f"with missing slot {e}: {template}")
                    error = e
                    pool.remove(template)
                else:
                    break
            else:
                continue
            break
        else:
            raise error or IndexError("no dialog lines to render")
        line = random.choice(sorted(expand(line)))
        if values:
            token_re = re.compile(
                re.escape(marker) + r"(\d+)" + re.escape(marker)
            )
            line = token_re.sub(lambda m: values[int(m.group(1))], line)

        # Here's where we keep track of what we've said recently. Remember,
        # this is by line in the .dialog file, not by exact phrase, so the
        # unrendered template is remembered. A rendered line never equals the
        # template it came from when the template carries a {slot} or an
        # (a|b) group, and the filter above would then match nothing.
        self.recent_phrases.append(template)
        if (len(self.recent_phrases) >
                min(self.max_recent_phrases, len(self.templates.get(
                    template_name)) - self.loop_prevention_offset)):
            self.recent_phrases.pop(0)
        return line


@deprecated("use 'ovos_spec_tools.LocaleResources' to load .dialog resources",
            f"{VERSION_MAJOR + 1}.0.0")
def load_dialogs(dialog_dir: str,
                 renderer: Optional[MustacheDialogRenderer] = None) -> \
        MustacheDialogRenderer:
    """
    Load all dialog files within the specified directory.

    Args:
        dialog_dir (str): directory that contains dialog files
        renderer (MustacheDialogRenderer): instance to load files with
    Returns:
        a loaded instance of a dialog renderer
    """
    warnings.warn(
        "load_dialogs is deprecated; use 'ovos_spec_tools.LocaleResources' "
        "to load .dialog resources",
        DeprecationWarning, stacklevel=3)
    if renderer is None:
        renderer = MustacheDialogRenderer()

    directory = Path(dialog_dir)
    if not directory.exists() or not directory.is_dir():
        LOG.warning('No dialog files found: {}'.format(dialog_dir))
        return renderer

    for path, _, files in os.walk(str(directory)):
        for f in files:
            if f.endswith('.dialog'):
                renderer.load_template_file(f.replace('.dialog', ''),
                                            join(path, f))
    return renderer


@deprecated("use the OVOS-INTENT-2 §4.2 dialog renderer in 'ovos_spec_tools' "
            "('render' / 'DialogRenderer')", f"{VERSION_MAJOR + 1}.0.0")
def get_dialog(phrase: str, lang: str = None,
               context: Optional[dict] = None) -> str:
    """
    Looks up a resource file for the given phrase in the specified language.

    If no file is found, the requested phrase is returned as the string. This
    will use the default language for translations.

    Args:
        phrase (str): resource phrase to retrieve/translate
        lang (str): the language to use
        context (dict): values to be inserted into the string

    Returns:
        str: a randomized and/or translated version of the phrase
    """

    warnings.warn(
        "get_dialog is deprecated; use the OVOS-INTENT-2 §4.2 dialog renderer "
        "in 'ovos_spec_tools' ('render' / 'DialogRenderer')",
        DeprecationWarning, stacklevel=3)
    if not lang:
        log_deprecation("Expected a string lang and got None.", "0.1.0")
        try:
            from ovos_config.config import read_mycroft_config
            conf = read_mycroft_config()
            lang = conf.get('lang')
        except ImportError:
            LOG.warning("Config not provided and ovos_config not available")
            lang = "en-us"
        except FileNotFoundError:
            LOG.warning("Configuration file not found, default lang to 'en-us'")
            lang = "en-us"

    filename = join('text', lang.lower(), phrase + '.dialog')
    template = resolve_resource_file(filename)
    if not template:
        LOG.debug('Resource file not found: {}'.format(filename))
        return phrase

    stache = MustacheDialogRenderer()
    stache.load_template_file('template', template)
    if not context:
        context = {}
    return stache.render('template', context)


def join_list(items: list, connector: str, sep: Optional[str] = None,
              lang: Optional[str] = '') -> str:
    """
    Join a list into a phrase using the given connector word
    Examples:
        join_list([1,2,3], "and") ->  "1, 2 and 3"
        join_list([1,2,3], "and", ";") ->  "1; 2 and 3"
    Args:
        items (array): items to be joined
        connector (str): connecting word (resource name), like "and" or "or"
        sep (str, optional): separator character, default = ","
        lang (str, optional): an optional BCP-47 language code, if omitted
                              the default language will be used.
    Returns:
        str: the connected list phrase
    """

    if not items:
        return ""
    if len(items) == 1:
        return str(items[0])

    if not sep:
        sep = ", "
    else:
        sep += " "
    return (sep.join(str(item) for item in items[:-1]) +
            " " + translate_word(connector, lang) +
            " " + items[-1])
