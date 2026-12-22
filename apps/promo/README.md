# OnlyFinds promo (45 s, 1920x1080, 24 fps)

A Remotion film built from real screenshots of the web app, so every bit of UI text is crisp, with an original
instrumental synthesised in code.

```
npm install
npm run capture          # needs the web app on :3000 in demo mode (launch config "web-demo-dev")
python scripts/music.py  # writes public/audio/music.mp3 (numpy, scipy, ffmpeg)
npm run studio           # preview and scrub
npm run render           # writes out/onlyfinds-promo.mp4
```

- `capture` saves screenshots to `public/shots/` and element boxes to `src/boxes.json`; the film uses the boxes to
  lift real cards, panels and buttons off the screen in 3D.
- Renders use the installed Chrome (`remotion.config.ts`; override with `REMOTION_CHROME`) and PNG frames, since
  JPEG frames made small UI text shimmer.

## Walkthrough

`src/Walkthrough.tsx` is a second film: a captioned tour of every page, with the same music rearranged.

```
node scripts/capture-walkthrough.mjs demo   # needs the web app in demo mode; writes public/walk/ and src/walk-boxes.json
node scripts/capture-walkthrough.mjs live   # the "You" pages; needs live mode and the API
python scripts/music_walkthrough.py         # writes public/audio/walkthrough.mp3
npm run render:walkthrough                  # writes out/onlyfinds-walkthrough.mp4
```

`node scripts/capture-walkthrough.mjs readme` takes the four screenshots used in the main README (`public/readme/`, not
committed). Set `APP_URL` if the app isn't on port 3000.

## Music

`scripts/music.py`: 96 BPM, D minor (Dm, Bb, F, C). One bar is 2.5 s, so every cut lands on a downbeat. Muffled
pad and typing clicks under the hook, the drop at 0:05, pulled back for the stardust scene, a snare roll and riser
into the lightspeed jump at 0:17.5, full groove through the site tour, lead melody from 0:27.5, impact and swell
into the logo. UI clicks get glass taps and cuts get whooshes. Swap in any `public/audio/music.mp3` to replace it.
An optional `public/audio/vo.mp3` plays from 0:00.

## Beats

| time | scene | on screen |
| --- | --- | --- |
| 0:00 | Typed search, zoom through the bar | How does it know what you'll buy next? |
| 0:05 | Home page swings in, idea cards lift off, flies into space | Inside the Recommendation Engine |
| 0:10 | Flight through stardust, it gathers into two datasets, links light up, dive at lightspeed | Real Shopping Data / Amazon Reviews 2023 • Video Games & Electronics |
| 0:17.5 | Discover out of the flash, shopper picked, cards lift | Pick any shopper. |
| 0:20 | "Why this pick?" drawer slides in, camera turns to it | Trace hidden buyer patterns. |
| 0:22.5 | Preferences, parsed panel lifts, click Apply | Say what you want. |
| 0:25 | Feed re-deals card by card | Watch predictions adapt live. |
| 0:27.5 | Theme toggle, circular wipe to the light theme | Light or dark. Your call. |
| 0:30 | Evaluation scrolls to the model comparison | Scored on data it never saw. |
| 0:32.5 | Simulation, hit-rate bars grow | Replay real shopping trips. |
| 0:35 | Docs, article cards lift | Every step, documented. |
| 0:37.5 | Wall of every page pulls back and folds into the logo | OnlyFinds / See behind the recommendation algorithm |
