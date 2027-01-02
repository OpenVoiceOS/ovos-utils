# Media types
<!-- agent-hint
covers: the media entry, plugin stream and playlist types of the OVOS media player
source: ovos_utils/ocp.py
generated: no
verify: python3 docs/check_examples.py
see: utilities.md
-->

`ovos_utils.ocp` holds the data types of OVOS Common Playback (OCP), the media player. Its bus ID is `OCP_ID`, `ovos.common_play`.

## Example

```python
from ovos_utils.ocp import MediaEntry, MediaType, PlaybackType, Playlist

track = MediaEntry(uri="https://example.com/a.mp3", title="A",
                   media_type=MediaType.MUSIC, playback=PlaybackType.AUDIO,
                   length=180000)
queue = Playlist(title="My list")
queue.add_entry(track)
print(queue.current_track.title)  # A
print(queue.length)  # 180000
```

## MediaEntry

`length` is in milliseconds. The value `-1` means unknown or live.

| Field | Default |
| :--- | :--- |
| `uri` | `""` |
| `title` | `""` |
| `artist` | `""` |
| `match_confidence` | `0` |
| `skill_id` | `OCP_ID` |
| `playback` | `PlaybackType.UNDEFINED` |
| `status` | `TrackState.DISAMBIGUATION` |
| `media_type` | `MediaType.GENERIC` |
| `length` | `0` |
| `image` | `""` |
| `skill_icon` | `""` |
| `javascript` | `""` |

`as_dict` gives a dictionary, and `MediaEntry.from_dict()` builds an entry from one. `update(entry, skipkeys, newonly)` copies values from a dictionary or an entry. Two entries are equal when their `infocard` values are equal.

## PluginStream

A `PluginStream` names a stream that a stream extractor plugin turns into a URL. `stream` and `extractor_id` are necessary. Its URI is `<extractor_id>//<stream>`. `extract_media_entry()` needs `ovos-plugin-manager` and the extractor plugin.

## Playlist

A `Playlist` is a `list` of entries with a `position`. Give its fields as keyword arguments. A positional argument is an entry, or a list of entries.

| Method | Does |
| :--- | :--- |
| `add_entry(entry, index)` | Adds an entry, at the end by default |
| `remove_entry(entry)` | Removes an entry or an index |
| `replace(new_list)` | Replaces all entries |
| `next_track()`, `prev_track()` | Moves the position |
| `goto_track(track)`, `goto_start()` | Goes to an entry or to the first one |
| `sort_by_conf()` | Puts the highest `match_confidence` first |

A position outside the list goes back to `0`. `length` is `-1` when one entry has a negative length.

`Playlist.as_dict` keeps nested playlists in their original positions. `entries` returns the tracks and streams directly in the playlist. Only these entries contribute to `length`.

`dict2entry(track)` returns a `Playlist` for a dictionary with a `playlist` that is not empty. It returns a `PluginStream` for `extractor_id`, and a `MediaEntry` for `uri`. Other dictionaries raise `ValueError`.

## Enums

`ovos_utils/ocp.py` defines `MediaType`, `PlaybackType`, `PlaybackMode`, `PlayerState`, `MediaState`, `LoopState`, `TrackState` and `MatchConfidence`. See the [source file](../ovos_utils/ocp.py) for their values.

## Limits

- `Playlist.as_dict` drops the artist, media type and playback type ([#515](https://github.com/OpenVoiceOS/ovos-utils/issues/515)).
- `MediaEntry` and `PluginStream` have no album field ([#514](https://github.com/OpenVoiceOS/ovos-utils/issues/514)).

---
[← Service installer](service-installer.md) · [Home](index.md) · [Next →](utilities.md)
