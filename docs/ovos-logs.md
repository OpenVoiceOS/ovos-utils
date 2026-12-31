# Read service logs with ovos-logs
<!-- agent-hint
covers: how to slice, list, shrink and show the OVOS service logs with the ovos-logs command
source: ovos_utils/log_parser.py, pyproject.toml ([project.scripts])
generated: no
verify: python3 docs/check_examples.py
see: log.md
-->

`ovos-logs` reads the log files of the OVOS services. It comes with `ovos-utils`.

## Example

List the errors in `skills.log`:

```bash
ovos-logs list -e -l skills
```

The command prints one table for each log. The title has the log name and the levels, such as `skills (ERROR)`. The columns are the time, the message and the origin. With `-x`, or with more than one level, a level column is also there.

The parser reads lines of this form:

```text
<date> <time> - <source> - <location> - <level> - <message>
```

## Steps

1. Select the command: `slice`, `list`, `reduce` or `show`.
2. Select each log with `-l`: `-l bus -l skills`. With no `-l`, `slice`, `list` and `reduce` read all logs in the log directories.
3. To read another directory, give `-p <dir>`. The default is the directories from `get_log_paths()`.
4. For `slice`, set the time range with `-s` (start) and `-u` (until).
5. To also write the result to a file, give `-f <file>` (`slice` and `list`). `-f` with no value writes a file in your home directory.

## Commands

| Command | Does | Options |
| :--- | :--- | :--- |
| `ovos-logs slice` | Shows the lines in a time range | `-s`, `-u`, `-l`, `-p`, `-f` |
| `ovos-logs list` | Lists the lines of one or more levels | `-e`, `-w`, `-x`, `-d`, `-s`, `-u`, `-l`, `-p`, `-f` |
| `ovos-logs reduce` | Makes the log files smaller | `-s`, `-d`, `-l`, `-p` |
| `ovos-logs show` | Shows one log in a pager | `-l`, `-p` |

For `list`, `-e` selects errors, `-w` warnings, `-d` debug lines and `-x` tracebacks. Give at least one of them. `list` accepts `-s` and `-u`, but it lists the full file.

For `reduce`, `-s <bytes>` keeps the newest lines up to that size. `-d <date>` removes the entries before that date. With no `-s` and no `-d`, the command empties each log.

For `show`, `-l` is necessary. It accepts only a log name that the default log directories hold.

## Dates and times

The `slice` start default is the last `Loading message bus configs` line in `skills.log`. `ovos-bus-client` writes that line at debug level. With no such line, the start is the first time in `skills.log`. With no `skills.log`, the slice has no start limit. The end default is the current time.

Write a date as `DD-MM-YYYY`. When the `date_format` of `ovos-config` is `YMD`, write `YYYY-MM-DD`. The command reads the day first, also when `date_format` is `MDY`.

The time column is 24-hour time when `time_format` is `full`. When it is `half`, the column shows AM or PM. Without `ovos-config`, it is 24-hour time.

## Log directories

A `path` under `logging.<service>.logs` is not in the default directories. Give that directory with `-p`.

---
[← Logging](log.md) · [Home](index.md) · [Next →](process-utils.md)
