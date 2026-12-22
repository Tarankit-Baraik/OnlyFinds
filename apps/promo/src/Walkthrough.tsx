import type { ReactNode } from "react";
import { AbsoluteFill, Audio, Easing, Img, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AMBER, Cursor, INK, LOGO, MUTED, Ripple, SANS, TEAL, Words, inOut, mix, tw } from "./Promo";
import B from "./walk-boxes.json";

// Same grid as the promo: 24 fps, 96 BPM, one bar = 60 frames. Screens are 1600 px wide pages captured at 2.4x.
export const BAR = 60;
const ACCENT = "#8592f0";
type Box = { x: number; y: number; w: number; h: number };
const mid = (b: Box): [number, number] => [b.x + b.w / 2, b.y + b.h / 2];

// camera keys: [frame, page x, page y, zoom]. Zoom 1.2 shows the whole 1600 px page width.
type Key = [number, number, number, number];
const camera = (f: number, keys: Key[]) => {
  const n = keys.findIndex((k) => k[0] > f);
  if (n === 0) return keys[0];
  if (n < 0) return keys[keys.length - 1];
  const a = keys[n - 1], b = keys[n], p = tw(f, a[0], b[0], 0, 1, inOut);
  return [f, mix(a[1], b[1], p), mix(a[2], b[2], p), mix(a[3], b[3], p)] as Key;
};

// one page; later layers fade in on top at their frame, so a click swaps the real screen underneath the cursor
const Page = ({ layers, h = 900, keys, children }: { layers: [string, number][]; h?: number; keys: Key[]; children?: ReactNode }) => {
  const f = useCurrentFrame();
  const [, x, y, k] = camera(f, keys);
  // never show past the page edge
  const cx = Math.min(1600 - 960 / k, Math.max(960 / k, x)), cy = Math.min(h - 540 / k, Math.max(540 / k, y));
  return (
    <AbsoluteFill style={{ background: "#0f0f11", overflow: "hidden" }}>
      <div style={{ position: "absolute", left: 0, top: 0, width: 1600, height: h, transformOrigin: "0 0", transform: `translate(${960 - cx * k}px, ${540 - cy * k}px) scale(${k})` }}>
        {layers.map(([src, at]) => f >= at && <Img key={src} src={staticFile(`walk/${src}.png`)} style={{ position: "absolute", width: 1600, height: h, opacity: at ? tw(f, at, at + 7) : 1 }} />)}
        {children}
      </div>
    </AbsoluteFill>
  );
};

// cursor that visits each target and presses it: [click frame, x, y]
const Clicks = ({ from, stops }: { from: [number, number]; stops: [number, number, number][] }) => {
  const f = useCurrentFrame();
  let [x, y] = from;
  let press = 0;
  for (const [i, [at, tx, ty]] of stops.entries()) {
    const start = Math.max(at - 26, i ? stops[i - 1][0] + 4 : 0);
    const p = tw(f, start, at - 3, 0, 1, inOut);
    x = mix(x, tx, p); y = mix(y, ty, p);
    press = Math.max(press, interpolate(f, [at - 2, at, at + 4], [0, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
  }
  return (
    <>
      {stops.map(([at, tx, ty]) => <Ripple key={at} x={tx} y={ty} f={f - at} size={170} color={ACCENT} z={0} />)}
      <Cursor x={x} y={y} press={press} z={0} />
    </>
  );
};

const Frame = ({ n, name, lines, dur, children }: { n: number; name: string; lines: [string, number][]; dur: number; children: ReactNode }) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ opacity: tw(f, 0, 8) * (1 - tw(f, dur - 7, dur)) }}>
      {children}
      <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(8,8,10,.97) 0%, rgba(8,8,10,.86) 17%, transparent 36%)" }} />
      <div style={{ position: "absolute", left: 88, bottom: 172, display: "flex", alignItems: "center", gap: 16, fontFamily: SANS, fontSize: 28, color: INK, opacity: tw(f, 4, 14) }}>
        <span style={{ width: 44, height: 44, borderRadius: 22, background: ACCENT, color: "#0f0f11", fontWeight: 500, display: "grid", placeItems: "center", fontSize: 24 }}>{n}</span>{name}
      </div>
      {lines.map(([text, at], i) => f >= at && (
        <div key={text} style={{ position: "absolute", left: 88, bottom: 62 }}>
          <Words text={text} at={at + 6} out={(lines[i + 1]?.[1] ?? dur) - 9} size={72} stagger={1.4} />
        </div>
      ))}
    </AbsoluteFill>
  );
};

const Card = ({ title, sub, dur }: { title: string; sub: string; dur: number }) => {
  const f = useCurrentFrame();
  const draw = tw(f, 2, 40, 0, 1, inOut);
  return (
    <AbsoluteFill style={{ background: `radial-gradient(1000px 700px at 14% 90%, ${TEAL}26, transparent 70%), radial-gradient(1000px 700px at 86% 8%, ${AMBER}20, transparent 70%), #060607`, alignItems: "center", opacity: 1 - tw(f, dur - 10, dur) }}>
      <svg viewBox="-9 32 560 560" width="190" height="190" fill="none" stroke={INK} strokeWidth="32" strokeLinecap="round" strokeLinejoin="round" style={{ position: "absolute", top: 262 }}>
        <path d={LOGO} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - draw} />
      </svg>
      <div style={{ position: "absolute", top: 486 }}><Words text={title} at={16} size={150} /></div>
      <div style={{ position: "absolute", top: 694 }}><Words text={sub} at={26} size={40} serif={false} color={MUTED} stagger={2} /></div>
    </AbsoluteFill>
  );
};

/* ---------------- chapters ---------------- */

const WIDE: [number, number, number] = [800, 450, 1.2];
const chip: Box = { x: 305, y: 640, w: 365, h: 24 }; // the example sentence that is highlighted in prefs1.png

const Home = ({ dur }: { dur: number }) => (
  <Frame n={1} name="Home" dur={dur} lines={[["Pick a shopper, get 20 picks, see why.", 0], ["Five steps run every time someone asks.", 84]]}>
    <Page layers={[["home", 0]]} h={B.home.h} keys={[[0, ...WIDE], [70, 760, 480, 1.3], [106, 800, 1190, 1.32], [dur, 800, 1200, 1.36]]} />
  </Frame>
);

const Discover = ({ dur }: { dur: number }) => (
  <Frame n={2} name="Discover" dur={dur} lines={[["Choose a real, anonymous shopper.", 0], ["405 candidates in, 20 picks out.", 124]]}>
    <Page layers={[["p1", 0], ["menu", 50], ["p2", 90]]} keys={[[0, ...WIDE], [44, 560, 420, 1.6], [104, 560, 420, 1.6], [150, 1000, 560, 1.62], [dur, 1040, 570, 1.66]]}>
      <Clicks from={[900, 700]} stops={[[48, ...mid(B.p1.shopper)], [88, ...mid(B.menu.second)]]} />
    </Page>
  </Frame>
);

const Why = ({ dur }: { dur: number }) => {
  const f = useCurrentFrame();
  return (
    <Frame n={3} name="Why this pick?" dur={dur} lines={[["Open any pick to see how it got there.", 0], ["Five model ranks, one score, its final place.", 112]]}>
      <Page layers={[["p2", 0], ["why", 38], ["why2", 146]]} keys={[[0, 1000, 560, 1.4], [34, 900, 560, 1.5], [84, 1344, 330, 2], [128, 1344, 360, 2], [160, 1344, 440, 2], [dur, 1344, 450, 2.04]]}>
        {f < 60 && <Clicks from={[1100, 420]} stops={[[36, ...mid(B.p2.why)]]} />}
      </Page>
    </Frame>
  );
};

const Prefs = ({ dur }: { dur: number }) => (
  <Frame n={4} name="Preferences" dur={dur} lines={[["Say what you want in plain words.", 0], ["Gemini fills a checked form. It never picks products.", 104]]}>
    <Page layers={[["prefs0", 0], ["prefs1", 66]]} keys={[[0, ...WIDE], [48, 520, 560, 1.7], [84, 520, 560, 1.7], [124, 1160, 540, 1.75], [196, 1160, 560, 1.78], [dur, 1240, 620, 1.9]]}>
      <Clicks from={[900, 300]} stops={[[64, ...mid(chip)], [226, ...mid(B.prefs2.apply)]]} />
    </Page>
  </Frame>
);

const Adapted = ({ dur }: { dur: number }) => (
  <Frame n={4} name="Preferences" dur={dur} lines={[["The engine re-ranks the feed around them.", 0]]}>
    <Page layers={[["p1", 0], ["adapted", 26]]} keys={[[0, ...WIDE], [dur - 20, 900, 520, 1.45], [dur, 905, 520, 1.46]]} />
  </Frame>
);

const You = ({ dur }: { dur: number }) => (
  <Frame n={5} name="Be the shopper" dur={dur} lines={[["Start your own session.", 0], ["Like three Zelda products.", 68], ["A Switch controller now leads your picks.", 206]]}>
    <Page layers={[["you0", 0], ["you1", 48], ["you2", 140], ["you3", 186]]}
      keys={[[0, ...WIDE], [40, 700, 500, 1.5], [60, 700, 500, 1.5], [88, 860, 640, 1.45], [140, 860, 640, 1.45], [172, 1000, 480, 1.35], [226, 900, 560, 1.7], [dur, 890, 570, 1.74]]}>
      <Clicks from={[1000, 300]} stops={[[46, ...mid(B.you0.start)], [92, ...mid(B.you1.like1)], [112, ...mid(B.you1.like2)], [132, ...mid(B.you1.like3)], [182, ...mid(B.you2.picks)]]} />
    </Page>
  </Frame>
);

const Evaluation = ({ dur }: { dur: number }) => (
  <Frame n={6} name="Evaluation" dur={dur} lines={[["Scored once, on a period it never saw.", 0], ["Every model is on the chart, weak ones too.", 78], ["Speed is measured, stage by stage.", 172]]}>
    <Page layers={[["evaluation", 0]]} h={B.evaluation.h}
      keys={[[0, ...WIDE], [30, 800, 470, 1.24], [66, 800, 480, 1.26], [108, 800, 1190, 1.26], [160, 800, 1230, 1.28], [204, 800, 2560, 1.28], [dur, 800, 2570, 1.3]]} />
  </Frame>
);

const Simulation = ({ dur }: { dur: number }) => (
  <Frame n={7} name="Simulation" dur={dur} lines={[["Replay real shopping trips, step by step.", 0], ["How many shoppers reached each step is shown.", 92]]}>
    <Page layers={[["simulation", 0]]} h={B.simulation.h} keys={[[0, ...WIDE], [50, 800, 500, 1.26], [94, 800, 1010, 1.26], [dur, 800, 1020, 1.29]]} />
  </Frame>
);

const Docs = ({ dur }: { dur: number }) => (
  <Frame n={8} name="Docs" dur={dur} lines={[["Every design choice is written down.", 0]]}>
    <Page layers={[["docs", 0]]} keys={[[0, ...WIDE], [dur, 820, 440, 1.4]]} />
  </Frame>
);

const Theme = ({ dur }: { dur: number }) => {
  const f = useCurrentFrame();
  const at = 44, r = tw(f, at, at + 30, 0, 1900, Easing.inOut(Easing.quad));
  return (
    <Frame n={9} name="Themes" dur={dur} lines={[["Light or dark, one click.", 0]]}>
      <Page layers={[["p1", 0]]} keys={[[0, ...WIDE], [dur, 800, 450, 1.24]]}>
        <Img src={staticFile("walk/p1-light.png")} style={{ position: "absolute", width: 1600, height: 900, clipPath: `circle(${r}px at 1560px 860px)` }} />
        <Clicks from={[1200, 560]} stops={[[at - 2, 1560, 860]]} />
      </Page>
    </Frame>
  );
};

const CHAPTERS: [number, (p: { dur: number }) => ReactNode][] = [
  [2, ({ dur }) => <Card title="OnlyFinds" sub="Product walkthrough" dur={dur} />],
  [3, Home], [4, Discover], [4, Why], [4, Prefs], [2, Adapted], [5, You], [4, Evaluation], [3, Simulation], [2, Docs], [2, Theme],
  [3, ({ dur }) => <Card title="OnlyFinds" sub="See behind the recommendation algorithm" dur={dur} />],
];
export const WALK_TOTAL = CHAPTERS.reduce((a, [bars]) => a + bars, 0) * BAR;

export const Walkthrough = () => {
  let at = 0;
  return (
    <AbsoluteFill style={{ background: "#0a0a0c" }}>
      {CHAPTERS.map(([bars, Scene], i) => {
        const from = at, dur = bars * BAR;
        at += dur;
        return <Sequence key={i} from={from} durationInFrames={dur}><Scene dur={dur} /></Sequence>;
      })}
      <Audio src={staticFile("audio/walkthrough.mp3")} volume={0.7} />
    </AbsoluteFill>
  );
};
