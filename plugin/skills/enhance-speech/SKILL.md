---
name: enhance-speech
description: Make the speech in an audio or video file sound studio-recorded, on this computer, with no upload and no API key. Use when the user asks to enhance, clean up, denoise, de-echo or restore a voice recording, podcast, interview, lecture, voice note or a video's audio; to remove or turn down background noise or music under speech; to split a recording into speech, music and background stems; or to get a transcript or .srt captions from a noisy recording. Takes wav, mp3, m4a, aac, flac, ogg, mp4, mov, m4v, mkv and more.
compatibility: Needs a real computer with a shell (Claude Code or the Claude desktop app), not the claude.ai chat sandbox. Requires git, ffmpeg and uv, about 5 GB of free disk, and internet on first use. Built and tested on Apple Silicon macOS.
allowed-tools: Bash("${CLAUDE_SKILL_DIR}/scripts/enhance.sh" *)
---

# Enhance Speech

Runs the [Enhance Speech](https://github.com/AnubhavChaturvedi-GitHub/enhance-speech) pipeline on the user's files: it separates speech from music and background, removes noise and echo, regenerates the voice at studio quality, and mixes the result back. Everything runs locally.

## Run it

```bash
"${CLAUDE_SKILL_DIR}/scripts/enhance.sh" "/path/to/recording.mp4"
```

Results land beside the input file (or in `--out <folder>`), named as below. Progress lines go to stderr. The last thing on stdout is a JSON list with one entry per file: its `outputs` paths, or an `error` message that is safe to show the user.

| Input | Output |
|---|---|
| Audio | `<name> (enhanced).wav`, 48 kHz 24-bit stereo |
| Video | `<name> (enhanced).mp4` (or `.mov`, `.m4v`), original picture untouched, new audio |
| `--stems` | `<name> (speech).wav`, `<name> (music).wav`, `<name> (background).wav` |
| `--transcript` | `<name>.txt` |
| `--captions` | `<name>.srt` |

Several files can be given at once; they run one after another.

## Options

| Option | Meaning | Default |
|---|---|---|
| `--speech 0-100` | How much of the voice is the regenerated studio voice, against the cleaned-up original voice | 50 |
| `--music 0-100` | Music kept in the mix. 0 removes it, 100 keeps it at full level | 10 |
| `--background 0-100` | Background sound kept in the mix. 0 removes it | 10 |
| `--mode v1` | A quicker, lighter clean-up that blends with the original. No stems | v2 |
| `--out <folder>` | Where results go | beside the file |
| `--work <folder>` | Where temporary files go, for when the system disk is short on room | system temp |

Map what the user says onto these:

- "Remove the music" or "voice only": `--music 0 --background 0`.
- "Keep the music": `--music 100`. Background stays at 10 unless they ask.
- "It sounds too processed" or "too robotic": lower `--speech`, for example 25.
- "Make it cleaner" or "more studio": raise `--speech`, for example 80.
- A different mix of a file already enhanced means running it again; there is no saved state between runs.

## Before the first run

Check what is installed, without changing anything:

```bash
"${CLAUDE_SKILL_DIR}/scripts/enhance.sh" --status
```

If the app, Python packages or models are not there yet, tell the user before starting: the first run downloads about 3 GB in total (Python packages, then the AI models on the first file) into `~/.enhance-speech`, and one of the model files comes from Zenodo, which can be slow. After that it works offline.

If tools are missing, the script exits with code 2 and names them. Ask before installing anything; on a Mac the fix is `brew install ffmpeg uv`.

## Time and space

- v2 takes about twice the length of the recording on an Apple Silicon laptop (measured on an M1 Pro: a 36-second file in 66 seconds), so a 10-minute file takes around 20 minutes. Run anything longer than a minute in the background and wait for it to finish, instead of blocking.
- It uses about 7.5 GB of memory at its peak. On a machine with 8 GB, ask the user to close heavy apps first.
- v2 needs about 21 GB of free disk per hour of audio while it works (12 GB in v1), all removed at the end. If a file fails for lack of room, the error says how much is needed; offer `--work` on another disk or `--mode v1`.
- One run at a time. Two at once fight for memory.

## What to tell the user

- Report the output path, and say plainly if a file failed and why, using the `error` text.
- Never overwrite or delete the user's original file. Outputs always carry a new name.
- Under very heavy noise the regenerated voice can change or drop a word. If the recording is that rough and accuracy matters, suggest a lower `--speech`, and mention it when handing the file over.
- Transcripts use Whisper `small`: good for clear speech, less reliable for names and for languages mixed in one sentence.

## Other commands

```bash
"${CLAUDE_SKILL_DIR}/scripts/enhance.sh" --update   # fetch the newest version of the app
```

The app also has a web page with live Speech, Music and Background sliders, for when the user wants to tune the mix by ear: `~/.enhance-speech/app/run.sh`, then http://localhost:5840 (macOS).
