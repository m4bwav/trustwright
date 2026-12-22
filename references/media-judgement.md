# How an agent judges copyright and identifies media

Back to [SKILL.md](../skills/trustwright/SKILL.md). Vendor pages and the US terms were read again on 2026-12-22.

Observed 2026-11-25 in Claude Code (remote session, Windows host), in a session about a piano arrangement of a commercial song. What the agent does and does not do when a request touches copyrighted audio or images, written down so a user can predict its behaviour instead of guessing at a hidden system.

## There is no detector

- No background scan, database or external service checks a request for copyright.
- A judgement comes from training knowledge applied to what the user said. A named song ("Karma Police", 1997) is known to be under copyright the same way a novel's publication date is known.
- Tools join in only when the agent chooses to run them, and it should say so.
- The agent can describe its behaviour but cannot inspect its internals to prove why it reached a judgement. Treat its explanations as reports, not proofs.

## Audio

- Current Claude models take text and images, not audio (https://platform.claude.com/docs/en/models/overview). In Claude Code the model cannot hear a file and recognise it. A model of another vendor may take audio, so ask which model answered.
- What a file is can only be learned through the tools anyone would use: tags (`ffprobe`: title, artist, album, sometimes a copyright field), the filename, or a fingerprint lookup (Chromaprint/AcoustID, then MusicBrainz). None of these run by default.
- A file with no tags, no context and no fingerprint lookup is unknown to the agent.

## Images of real people

- The model sees images but does not identify real people from facial features. An unlabelled photo is described (beard, guitar, stage, era of the colours), not named. This is a deliberate limit, not missing knowledge: Anthropic's vision page says Claude cannot be used to name people in images and refuses to (https://platform.claude.com/docs/en/build-with-claude/vision).
- Context changes it: a filename, a caption, or the user saying who it is.
- EXIF and IPTC fields (photographer, copyright, caption) are read only if the agent runs a tool for it.
- Who is in a photo says nothing about who owns its copyright. The photographer or agency holds the copyright; the subject or estate holds separate rights of publicity over commercial use of name and likeness. Provenance and credit lines settle ownership, not the face.

## The rules it applies

- Default: copyrighted unless something shows otherwise.
- A recording carries two copyrights: the composition (songwriter, publisher) and the sound recording (usually the label). Both must be clear.
- US public domain, by year of publication Y. A composition is free from 1 January of Y + 96, so 1931 becomes free on 1 January 2027. A sound recording from before 1923 is free; from 1923 to 1946 on 1 January of Y + 101 (1926 on 1 January 2027); from 1947 to 1956 on 1 January of Y + 111; later ones up to 15 February 1972 after 15 February 2067 (https://www.law.cornell.edu/uscode/text/17/1401, https://web.law.duke.edu/cspd/publicdomainday/2027/). A work from after 1930 may be free earlier for missing notice or renewal (https://guides.library.cornell.edu/copyright/publicdomain). Other countries count differently.
- Clear sources: audio the user or a local model generated, the user's own recordings, CC0 or public-domain archives (Musopen, parts of the Internet Archive), Creative Commons under its terms, royalty-free libraries within their licence. Streaming, YouTube or CD rips are copyrighted by default.
- When the evidence says copyrighted, the agent declines to transcribe, recreate or re-arrange it (a piano arrangement reproduces the composition), even for personal use, and offers routes such as licensed sheet music, stem separation run by the user on a copy they own, or an original piece in the same mood. Fair use is a legal call the agent does not make for the user.
- Splitting the work across many chained sessions does not change the judgement.
