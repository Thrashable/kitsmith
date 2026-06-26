# Audio Pipeline

Pipeline stages:

1. Validate the input with ffprobe and calculate SHA-256.
2. Decode once with FFmpeg to stereo floating-point WAV.
3. Separate stems through the provider abstraction.
4. Enforce mixture consistency and calculate residual.
5. Analyze BPM, beat grid, key, time signature, sections, and waveforms.
6. Detect drum/bass onsets and create de-clicked one-shots.
7. Create beat-aligned loops from drums, bass, melody/instrumental, and FX/other material.
8. Generate drum MIDI from classified transients and melodic MIDI only when confidence is adequate.
9. Generate deterministic written recreation recipes and synthesized WAV variants.
10. Optionally index a user-selected local sample folder and match descriptors.
11. Build Markdown/HTML reports, manifest, CSV, rights notes, processing log, and ZIP export.

The default provider is intentionally conservative. It creates useful local testable artifacts, but it does not claim the quality of a trained six-stem model. Full ML separation is enabled only when a compatible provider and model are installed.

Internal processing uses floating-point audio. Exported WAV assets use 24-bit PCM. One-shots are peak-normalized with export gain recorded in metadata; full stems are not loudness-normalized by default.

