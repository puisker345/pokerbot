# Original snapshots

originals/bot_v9d.py and originals/bot_v9f.py are historical snapshots of the user-provided files. They contain the original fallback bug and historical version, replay and timing notes. Those notes are source history, not independently verified current claims.

Use the root bot.py or variants/bot_v9d.py for the corrected code. The only runtime change is the distinct-card fallback; module documentation also changes. tests/test_provenance.py compares the original and current ASTs after the documented replacement and verifies the preserved-file hashes.

provenance.json records original and supplied-kit fingerprints and redistribution permission. The final submitted version remains uncertain. No commit history was manufactured for these files: the repository's initial import is dated when it was actually prepared.
