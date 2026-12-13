# Turkic UI catalogs — AI draft, native review needed

Each `<code>.json` maps the Turkish source string to the translation (all 565
strings of `locales/en.json`). Written by Claude on 2026-12-12 from the Turkish
source with the English as reference; no native speaker has reviewed them.
Curated entries in `turkic_locales.py` (VOCABULARY / WORKSPACE / SLOGANS) win
over these files. Placeholders `{0}` and line breaks are checked by
`development/test_free_edition_features.py`.

| Code | Language | Self-assessed confidence | Review first |
|---|---|---|---|
| az | Azerbaijani | high | snapping, preview jump |
| tk | Turkmen | fairly high | transparency, clipping, snapping |
| uz | Uzbek | fairly high | playhead, clipboard, Undo vs Cancel |
| kk | Kazakh | high | snapping, Fit |
| ky | Kyrgyz | fairly high | Fit, playhead |
| tt | Tatar | fairly high | Reset, shortcuts |
| ba | Bashkir | medium–fairly high | duration, installation, audio messages |
| ug | Uyghur | medium | document, compress, lossless, subtitles |
| crh | Crimean Tatar | medium | resolution, preview, "could not" pattern |
| kaa | Karakalpak | medium | default, transparency, loanword spelling, capital Í |
| gag | Gagauz | medium–low | present-tense spelling, "osaydı", ~60 strings equal to Turkish |
| cv | Chuvash | medium | default, shortcuts, playhead |
| sah | Sakha | medium | compress, snapping, long error strings |
| tyv | Tuvan | medium–low | resolution, compress, imperative forms |
| nog | Nogai | medium–low | settings, link, resolution, lossless |
| krc | Karachay-Balkar | medium | unsupported, snapping; slogan uses ж, rest дж |
| kum | Kumyk | low–medium | settings, delete, quality, on/off |
| alt | Southern Altai | low–medium | whole file |
| kjh | Khakas | low–medium | whole file (many Russian loans) |
| cjs | Shor | low | whole file (verb endings, many Russian loans) |

Technical audio terms (gain, peak, clipping, true peak, Limiter) stay in Latin
as in the Turkish source.
