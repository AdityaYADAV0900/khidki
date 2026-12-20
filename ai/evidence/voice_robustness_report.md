# Phase 7 — Real-Audio Speech Robustness & Error Attribution Report

> **Honesty Note:** Audio probes were generated via `edge-tts` (`hi-IN-SwaraNeural`), acoustically perturbed (`quiet` `0.18x`, `noisy` Gaussian background, `fast_clipped` `1.25x`), and transcribed locally via `faster-whisper` (`small`, `int8`). Not a substitute for rural household field recordings.

## 1. Acoustic Condition Breakdown (`faster-whisper small` -> `KhidkiPipeline`)
| Condition | Clips | Mean WER | Mean CER | Clean Text Status | ASR Transcript Status | False-Safe (ASR) |
|---|---:|---:|---:|---|---|---:|
| `clean` | 5 | 0.2938 | 0.0932 | 4/5 | 3/5 | 0 |
| `quiet` | 5 | 0.3223 | 0.1106 | 4/5 | 3/5 | 0 |
| `noisy` | 5 | 0.4030 | 0.1535 | 4/5 | 3/5 | 0 |
| `fast_clipped` | 5 | 0.3263 | 0.1242 | 4/5 | 2/5 | 0 |

## 2. Error Attribution & Latency Summary
- **Total Audio Clips Evaluated:** 20
- **Overall Mean WER / CER:** `0.3363` / `0.1204`
- **Clean Transcript Accuracy:** 16/20 | **ASR Transcript Accuracy:** 11/20
- **Clean False-Safe:** `0` | **ASR False-Safe:** `0`
- **Error Attribution:** ASR-caused `5`, Both-wrong `4`
- **Latency:** Mean Whisper ASR `6323.8 ms`, Mean NLP `28.99 ms`

## 3. Wake-Word Benchmark (`Nami` vs Hindi Distractors)
- **Precision:** `1.0000` | **Recall:** `1.0000` | **F1:** `1.0000` | **False Activation Rate:** `0.0000` (`fp=0/5`)
