# Approved public penalty-system wording

Owner-approved concise English copy. This replaces the older public wording that used “Race ban”. Preserve the native animated alert emoji. This reference is not a scheduled feed post and does not send a message.

```text
<a:alert:1421989065451896946> **PENALTY SYSTEM** <a:alert:1421989065451896946>

- 🟢 **No action** — Racing incident.
- ⏱️ **+5 seconds** — Reckless move significantly affecting another driver’s pace.
- 🚨 **+20 seconds** — Reckless move critically affecting another driver’s race.
- 📉 **−10 championship points** — Deliberate retaliation.
- ⚠️ **+1 / +2 / +3 outstanding penalties** — Depending on severity; may accompany other sanctions.
- ⛔ **Round ban** — At 3 outstanding penalties; counter resets, surplus carries over.
- 🛑 **League ban** — After reaching the outstanding threshold twice.
- 🔨 **Servers and Discord ban** — Trolling, deliberate ramming or serious misconduct.
```

`No action` describes a racing-incident decision, not a numeric sanction or an instruction to mutate ACSM. Keep the existing machine sanction keys in config/stewarding.json. Stewards select sanctions; CM must not infer intent or severity automatically. Outstanding awards may be combined with seconds/points. Follow OWNER_DECISIONS.md and ACSM-Penalties-POST.md for thresholds, history, authorization and verified enforcement. Public summary wording does not override those implementation requirements.
