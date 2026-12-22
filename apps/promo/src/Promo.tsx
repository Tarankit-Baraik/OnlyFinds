import type { CSSProperties, ReactNode } from "react";
import {
  AbsoluteFill, Audio, Easing, Img, Sequence, getStaticFiles, interpolate, random, staticFile, useCurrentFrame,
} from "remotion";
import { loadFont as loadSerif } from "@remotion/google-fonts/InstrumentSerif";
import { loadFont as loadSans } from "@remotion/google-fonts/Inter";
import BOX from "./boxes.json";

export const FPS = 24;
const s = (sec: number) => Math.round(sec * FPS);
export const TOTAL = s(45);

export const SERIF = loadSerif("normal", { weights: ["400"], subsets: ["latin"] }).fontFamily;
export const SANS = loadSans("normal", { weights: ["400", "500"], subsets: ["latin"] }).fontFamily;

export const INK = "#ededf0";
export const MUTED = "#a3a3ab";
export const TEAL = "#2ec4b6";
export const AMBER = "#f2a541";

// scene starts in seconds. 96 BPM: one bar = 2.5 s, so every cut lands on a downbeat of scripts/music.py
const T = {
  hook: 0, hero: 5, data: 10, pick: 17.5, trace: 20, prefs: 22.5, adapt: 25, light: 27.5,
  evaluation: 30, simulation: 32.5, docs: 35, outro: 37.5, end: 45,
};

type Box = { x: number; y: number; w: number; h: number };
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.bezier(0.22, 1, 0.36, 1);
export const inOut = Easing.inOut(Easing.cubic);
// eased tween with no overshoot: lands exactly on `to`, so nothing creeps (creeping 3D is what made the old cut shimmer)
export const tw = (f: number, a: number, b: number, from = 0, to = 1, e = ease) =>
  interpolate(f, [a, b], [from, to], { ...clamp, easing: e });
export const mix = (a: number, b: number, p: number) => a + (b - a) * p;

/* ---------------- shared pieces ---------------- */

const DUST = Array.from({ length: 36 }, (_, i) => ({
  x: random(`dx${i}`) * 1920, y: random(`dy${i}`) * 1080, r: 2 + random(`dr${i}`) * 5,
  v: 0.15 + random(`dv${i}`) * 0.5, c: random(`dc${i}`) < 0.5 ? TEAL : AMBER,
}));

// matte backdrop: near-black, teal and amber rim glows, drifting bokeh dust, film grain, vignette
const Stage = ({ glow = 1 }: { glow?: number }) => {
  const f = useCurrentFrame();
  const drift = Math.sin(f / 70) * 6;
  return (
    <AbsoluteFill style={{ background: "#060607" }}>
      <AbsoluteFill style={{ opacity: glow, background: `radial-gradient(1000px 700px at ${12 + drift}% 88%, ${TEAL}26, transparent 70%)` }} />
      <AbsoluteFill style={{ opacity: glow, background: `radial-gradient(1000px 700px at ${88 - drift}% 8%, ${AMBER}20, transparent 70%)` }} />
      <svg width="1920" height="1080" style={{ position: "absolute" }}>
        {DUST.map((d, i) => (
          <circle key={i} cx={(d.x + f * d.v * 3) % 1960 - 20} cy={d.y - f * d.v} r={d.r} fill={d.c} opacity={0.12 + 0.1 * Math.sin(f / 20 + i)} style={{ filter: "blur(2px)" }} />
        ))}
      </svg>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at center, transparent 50%, rgba(0,0,0,.7) 100%)" }} />
      <svg width="1920" height="1080" style={{ position: "absolute", opacity: 0.06, mixBlendMode: "overlay" }}>
        <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={Math.floor(f / 2) % 50} /></filter>
        <rect width="100%" height="100%" filter="url(#grain)" />
      </svg>
    </AbsoluteFill>
  );
};

type Cam = { x?: number; y?: number; z?: number; rx?: number; ry?: number; rz?: number; k?: number };
const camCss = ({ x = 0, y = -100, z = 0, rx = 8, ry = 0, rz = 0, k = 0.66 }: Cam) =>
  `translate3d(${x}px, ${y}px, ${z}px) rotateX(${rx}deg) rotateY(${ry}deg) rotateZ(${rz}deg) scale(${k})`;

const RIM = `0 90px 180px rgba(0,0,0,.75), 0 0 0 1.5px rgba(255,255,255,.09), -50px 10px 140px -30px ${TEAL}88, 50px -10px 140px -30px ${AMBER}77`;

// a floating display holding a real screenshot. Children live in page coords and keep their own 3D (exploded view).
const Display = ({ src, cam, children, opacity = 1, height = 1080 }: {
  src: string; cam: Cam; children?: ReactNode; opacity?: number; height?: number;
}) => (
  <AbsoluteFill style={{ perspective: 2000, perspectiveOrigin: "50% 42%" }}>
    <div style={{ position: "absolute", left: 0, top: 0, width: 1920, height, transformStyle: "preserve-3d", transform: camCss(cam), transformOrigin: "50% 50%", opacity }}>
      <Img src={staticFile(`shots/${src}.png`)} style={{ position: "absolute", width: 1920, height, borderRadius: 26, boxShadow: RIM }} />
      <div style={{ position: "absolute", inset: 0, borderRadius: 26, background: "linear-gradient(180deg, rgba(255,255,255,.07), transparent 16%)" }} />
      {children}
    </div>
  </AbsoluteFill>
);

// a tall page scrolled inside a clipped window (scroll in CSS px)
const ScrollDisplay = ({ src, cam, scroll, pageH, children }: { src: string; cam: Cam; scroll: number; pageH: number; children?: ReactNode }) => (
  <AbsoluteFill style={{ perspective: 2000, perspectiveOrigin: "50% 42%" }}>
    <div style={{ position: "absolute", left: 0, top: 0, width: 1920, height: 1080, transform: camCss(cam), transformOrigin: "50% 50%", borderRadius: 26, overflow: "hidden", boxShadow: RIM }}>
      <div style={{ position: "absolute", left: 0, top: -scroll, width: 1920, height: pageH }}>
        <Img src={staticFile(`shots/${src}.png`)} style={{ width: 1920, height: pageH, display: "block" }} />
        {children}
      </div>
      <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(255,255,255,.07), transparent 16%)" }} />
    </div>
  </AbsoluteFill>
);

// a piece of the screenshot lifted off the display
const Lift = ({ src, box, z, glow = 0, extra = "", radius = 18, clipH = 1080 }: {
  src: string; box: Box; z: number; glow?: number; extra?: string; radius?: number; clipH?: number;
}) => {
  const h = Math.min(box.h, clipH - box.y);
  return (
    <div style={{
      position: "absolute", left: box.x, top: box.y, width: box.w, height: h, borderRadius: radius,
      backgroundImage: `url(${staticFile(`shots/${src}.png`)})`, backgroundSize: "1920px 1080px", backgroundPosition: `${-box.x}px ${-box.y}px`,
      transform: `translateZ(${z}px) ${extra}`, transformOrigin: "50% 50%",
      boxShadow: `0 ${z * 0.4}px ${z * 0.9}px rgba(0,0,0,${Math.min(0.7, z / 150)}), 0 0 0 1px rgba(255,255,255,${0.05 + glow * 0.5})${glow ? `, 0 0 ${60 * glow}px ${TEAL}` : ""}`,
    }} />
  );
};

// kinetic type: each word rises out of its own mask, then the line blurs away
export const Words = ({ text, at = 0, out, size = 84, serif = true, color = INK, stagger = 2.5, style }: {
  text: string; at?: number; out?: number; size?: number; serif?: boolean; color?: string; stagger?: number; style?: CSSProperties;
}) => {
  const f = useCurrentFrame();
  const gone = out === undefined ? 0 : tw(f, out, out + 8);
  return (
    <div style={{
      fontFamily: serif ? SERIF : SANS, fontSize: size, color, lineHeight: 1.08, letterSpacing: serif ? "-0.015em" : "-0.01em",
      opacity: 1 - gone, filter: gone ? `blur(${gone * 12}px)` : undefined, transform: `translateY(${-gone * 20}px)`, ...style,
    }}>
      {text.split(" ").map((w, i) => {
        const p = tw(f - at - i * stagger, 0, 14);
        return (
          <span key={i} style={{ display: "inline-block", overflow: "hidden", verticalAlign: "top", paddingBottom: "0.14em", marginRight: "0.24em" }}>
            <span style={{ display: "inline-block", transform: `translateY(${(1 - p) * 105}%) rotate(${(1 - p) * 4}deg)`, opacity: p }}>{w}</span>
          </span>
        );
      })}
    </div>
  );
};

const Caption = ({ text, dur, at = 5 }: { text: string; dur: number; at?: number }) => (
  <>
    <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(6,6,7,.92) 0%, rgba(6,6,7,.6) 22%, transparent 40%)" }} />
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 84 }}>
      <Words text={text} at={at} out={dur - 9} />
    </AbsoluteFill>
  </>
);

export const Cursor = ({ x, y, press, z = 120 }: { x: number; y: number; press: number; z?: number }) => (
  <svg width="54" height="54" viewBox="0 0 24 24" style={{ position: "absolute", left: x, top: y, transform: `translateZ(${z}px) scale(${1 - press * 0.18})`, transformOrigin: "0 0", filter: "drop-shadow(0 6px 12px rgba(0,0,0,.6))" }}>
    <path d="M4 2l15 9.5-6.6 1.4 3.8 7.4-2.7 1.4-3.8-7.4L4 19z" fill="#fff" stroke="#111" strokeWidth="1.2" strokeLinejoin="round" />
  </svg>
);

export const Ripple = ({ x, y, f, size = 900, color = TEAL, z = 100 }: { x: number; y: number; f: number; size?: number; color?: string; z?: number }) => {
  if (f < 0 || f > 24) return null;
  const p = tw(f, 0, 22, 0, 1, Easing.out(Easing.quad));
  return (
    <div style={{
      position: "absolute", left: x - (size * p) / 2, top: y - (size * p) / 2, width: size * p, height: size * p, borderRadius: "50%",
      border: `4px solid ${color}`, opacity: (1 - p) * 0.95, boxShadow: `0 0 70px ${color}, inset 0 0 70px ${color}66`, transform: `translateZ(${z}px)`,
    }} />
  );
};

// cursor glide from a point to a target, with a press at `click`
const useClick = (f: number, from: [number, number], to: [number, number], start: number, click: number) => {
  const m = tw(f, start, click - 2, 0, 1, inOut);
  return { x: mix(from[0], to[0], m), y: mix(from[1], to[1], m), press: interpolate(f, [click - 2, click, click + 3], [0, 1, 0], clamp) };
};

// whip transitions: blur + slide in at the start, out at the end
const Whip = ({ dur, children, inF = 7, outF = 6, dir = 1, noIn = false, noOut = false }: {
  dur: number; children: ReactNode; inF?: number; outF?: number; dir?: number; noIn?: boolean; noOut?: boolean;
}) => {
  const f = useCurrentFrame();
  const a = noIn ? 0 : tw(f, 0, inF, 1, 0, Easing.out(Easing.cubic));
  const b = noOut ? 0 : tw(f, dur - outF, dur, 0, 1, Easing.in(Easing.cubic));
  const x = (a - b) * 640 * dir;
  const blur = (a + b) * 34;
  return (
    <AbsoluteFill style={{ transform: `translateX(${x}px)`, filter: blur > 0.3 ? `blur(${blur}px)` : undefined, opacity: 1 - Math.max(a, b) * 0.5 }}>
      {children}
    </AbsoluteFill>
  );
};

const center = (b: Box): [number, number] => [b.x + b.w / 2, b.y + b.h / 2];

/* ---------------- scenes ---------------- */

const Hook = () => {
  const f = useCurrentFrame();
  const query = "wireless gaming headset";
  const typed = query.slice(0, Math.max(0, Math.floor((f - 24) / 1.6))); // matches TYPE_START / TYPE_STEP in music.py
  const caret = Math.floor(f / 10) % 2 === 0 || (f > 24 && typed.length < query.length);
  const appear = tw(f, 6, 22);
  const lift = tw(f, 60, 74, 0, -80);
  const dive = tw(f, 104, 120, 0, 1, Easing.in(Easing.cubic)); // zoom through the bar into the site
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", transform: `scale(${1 + dive * 7})`, opacity: 1 - dive, filter: dive ? `blur(${dive * 10}px)` : undefined }}>
        <div style={{
          width: 1000, height: 96, borderRadius: 48, display: "flex", alignItems: "center", gap: 24, padding: "0 36px",
          background: "rgba(255,255,255,.045)", border: "1.5px solid rgba(255,255,255,.14)", opacity: appear,
          transform: `translateY(${lift}px) scale(${0.94 + appear * 0.06})`, boxShadow: `0 0 ${60 + 40 * Math.sin(f / 8)}px -16px ${TEAL}88`,
        }}>
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke={MUTED} strokeWidth="2" strokeLinecap="round"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          <span style={{ fontFamily: SANS, fontSize: 40, color: INK }}>
            {typed}<span style={{ opacity: caret ? 1 : 0, color: TEAL }}>|</span>
          </span>
        </div>
        <div style={{ position: "absolute", top: 590 }}>
          <Words text="How does it know what you’ll buy next?" at={64} size={74} serif={false} stagger={2} style={{ fontWeight: 500 }} />
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const Hero = () => {
  const f = useCurrentFrame();
  const dur = s(5);
  const arrive = tw(f, 0, 26, 0, 1, Easing.out(Easing.cubic));
  const away = tw(f, dur - 22, dur, 0, 1, Easing.in(Easing.cubic)); // flies off into space
  const cam: Cam = {
    z: mix(-1400, -120, arrive) - away * 3200, y: mix(60, -110, arrive),
    rx: mix(32, 10, arrive) + f * 0.02, ry: mix(-30, -8, arrive) + f * 0.12, rz: mix(-6, 0, arrive),
  };
  return (
    <AbsoluteFill>
      <Stage />
      <Display src="home" cam={cam} opacity={1 - away}>
        {BOX.home.map((b, i) => <Lift key={i} src="home" box={b} z={tw(f, 22 + i * 4, 40 + i * 4, 0, 110)} glow={tw(f, 30 + i * 4, 44 + i * 4, 0, 0.4)} />)}
      </Display>
      <Caption text="Inside the Recommendation Engine" dur={dur - 6} at={18} />
    </AbsoluteFill>
  );
};

/* stardust: fly through it, it gathers into two datasets, links light up, then dive through the links at lightspeed */
const NODES = 720;
const STARS = Array.from({ length: 1200 }, (_, i) => {
  const cl = i % 2;
  const a = random(`a${i}`) * Math.PI * 2;
  const r = Math.sqrt(random(`r${i}`)) * 560;
  return {
    node: i < NODES, cl,
    fx: (random(`x${i}`) - 0.5) * 8000, fy: (random(`y${i}`) - 0.5) * 5000, fz: random(`z${i}`) * 5950,
    cx: (cl ? 840 : -840) + Math.cos(a) * r, cy: Math.sin(a) * r * 0.72,
    size: 2 + random(`s${i}`) * 3.5,
    color: random(`c${i}`) < 0.8 ? (cl ? AMBER : TEAL) : random(`w${i}`) < 0.5 ? INK : cl ? TEAL : AMBER,
  };
});
// co-purchase links: mostly short hops inside a dataset, a few bridges between the two
const LINKS = Array.from({ length: 150 }, (_, i) => {
  const a = Math.floor(random(`la${i}`) * NODES);
  if (i % 6 === 0) return [a, (Math.floor(random(`lb${i}`) * (NODES / 2)) * 2 + 1 - (a % 2)) % NODES];
  let best = -1, bd = Infinity;
  for (let k = 0; k < 14; k++) {
    const b = (Math.floor(random(`lc${i}-${k}`) * (NODES / 2)) * 2 + (a % 2)) % NODES;
    const dd = (STARS[a].cx - STARS[b].cx) ** 2 + (STARS[a].cy - STARS[b].cy) ** 2;
    if (b !== a && dd < bd) { bd = dd; best = b; }
  }
  return [a, best];
});
const F = 900, NEAR = 50, DEPTH = 5950, Z0 = 2000;
const proj = (x: number, y: number, z: number) => ({ x: 960 + (x * F) / z, y: 540 + (y * F) / z, k: F / z });
const wrap = (z: number) => ((((z - NEAR) % DEPTH) + DEPTH) % DEPTH) + NEAR;
const hex2 = (v: number) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, "0");

const Data = () => {
  const f = useCurrentFrame();
  const dur = s(7.5);
  // flight: decelerating cruise for 40 frames
  const cruise = f < 40 ? 95 * f - (95 * f * f) / 80 : 1900;
  const speedCruise = f < 40 ? 95 * (1 - f / 40) : 0;
  const c = tw(f, 40, 88, 0, 1, inOut); // gather into the two datasets
  const u = Math.max(0, f - 108);
  const dive = 0.0509 * u ** 3; // camera dive: passes the clusters around frame 142, then lightspeed
  const speed = speedCruise + 3 * 0.0509 * u * u;
  const links = tw(f, 80, 100);
  const white = tw(f, dur - 22, dur, 0, 1, Easing.in(Easing.quad));
  const hyper = tw(speed, 40, 500);

  const pts = STARS.map((p) => {
    let x = p.fx, y = p.fy, z = wrap(p.fz - cruise - dive);
    if (p.node && c > 0) {
      const cz = Z0 - dive;
      if (cz > NEAR) { x = mix(p.fx, p.cx, c); y = mix(p.fy, p.cy, c); z = mix(wrap(p.fz - cruise), cz, c); }
    }
    const tail = z + Math.max(4, speed * 1.6);
    return { a: proj(x, y, z), b: proj(x, y, tail), z };
  });
  const fadeZ = (z: number) => tw(z, NEAR, 260) * (1 - tw(z, 4200, 5900));

  return (
    <AbsoluteFill style={{ background: "#030304" }}>
      <AbsoluteFill style={{ background: `radial-gradient(900px 600px at 50% 50%, ${TEAL}${hex2(16 + hyper * 50)}, transparent 70%)` }} />
      <svg width="1920" height="1080" style={{ position: "absolute" }}>
        <filter id="glow"><feGaussianBlur stdDeviation="3.5" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        <g filter="url(#glow)">
        {LINKS.map(([i, j], n) => {
          const A = pts[i], B = pts[j];
          if (A.z <= NEAR + 5 || B.z <= NEAR + 5 || c < 0.99) return null;
          const same = STARS[i].cl === STARS[j].cl;
          return <line key={`l${n}`} x1={A.a.x} y1={A.a.y} x2={B.a.x} y2={B.a.y} stroke={same ? STARS[i].color : INK}
            strokeOpacity={links * (same ? 0.55 : 0.35) * fadeZ(A.z)} strokeWidth={Math.min(6, (same ? 1.4 : 0.9) * A.a.k * 2.2)} />;
        })}
        {pts.map((p, i) => {
          const st = STARS[i];
          const o = (st.node ? 0.6 + 0.4 * c : 0.5) * fadeZ(p.z);
          if (o < 0.01 || p.a.x < -200 || p.a.x > 2120 || p.a.y < -200 || p.a.y > 1280) return null;
          const w = Math.min(6, Math.max(st.node ? 1.4 + c : 0.8, st.size * p.a.k * (st.node ? 0.9 + 0.9 * c : 0.9)));
          return <line key={i} x1={p.a.x} y1={p.a.y} x2={p.b.x} y2={p.b.y} stroke={hyper > 0.5 && i % 3 === 0 ? INK : st.color}
            strokeWidth={w} strokeLinecap="round" opacity={o} />;
        })}
        </g>
      </svg>
      <AbsoluteFill style={{ alignItems: "center", paddingTop: 96 }}>
        <Words text="Real Shopping Data" at={10} out={104} size={112} />
        <div style={{ marginTop: 18 }}>
          <Words text="Amazon Reviews 2023  •  Video Games & Electronics" at={58} out={104} size={36} serif={false} color={MUTED} stagger={1.5} />
        </div>
      </AbsoluteFill>
      {([["Video Games", proj(-840, 0, Z0).x], ["Electronics", proj(840, 0, Z0).x]] as const).map(([t, x]) => (
        <div key={t} style={{ position: "absolute", left: x - 220, width: 440, top: 790, textAlign: "center", opacity: tw(f, 76, 90) * (1 - tw(f, 104, 112)) }}>
          <span style={{ fontFamily: SANS, fontSize: 24, letterSpacing: "0.24em", textTransform: "uppercase", color: INK }}>{t}</span>
        </div>
      ))}
      <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 50%, #fff ${white * 60}%, ${TEAL}${hex2(white * 200)} ${white * 90}%, transparent 100%)`, opacity: white }} />
    </AbsoluteFill>
  );
};

const Pick = () => {
  const f = useCurrentFrame();
  const dur = s(2.5);
  const flash = 1 - tw(f, 0, 12);
  const arrive = tw(f, 0, 20, 0, 1, Easing.out(Easing.cubic));
  const cam: Cam = { z: mix(500, -60, arrive), rx: mix(4, 9, arrive), ry: mix(16, 6, arrive) - f * 0.1, k: 0.66 };
  const click = 23; // 0.95 s: CLICKS[0] in music.py
  const sh = BOX.discover.shopper;
  const cur = useClick(f, [1500, 1000], center(sh), 6, click);
  return (
    <AbsoluteFill>
      <Stage />
      <Display src="discover" cam={cam}>
        {BOX.discover.cards.map((b, i) => {
          const at = click + 2 + (i % 4) * 2 + Math.floor(i / 4) * 3;
          return <Lift key={i} src="discover" box={b} z={tw(f, at, at + 14, 0, i === 2 ? 150 : 70)} glow={i === 2 ? tw(f, click + 12, click + 20) : 0} />;
        })}
        <Lift src="discover" box={sh} z={tw(f, click - 6, click, 0, 40)} glow={tw(f, click, click + 4) * (1 - tw(f, click + 10, click + 20))} radius={12} />
        <Ripple x={center(sh)[0]} y={center(sh)[1]} f={f - click} size={700} />
        <Cursor x={cur.x} y={cur.y} press={cur.press} />
      </Display>
      <Caption text="Pick any shopper." dur={dur} at={4} />
      <AbsoluteFill style={{ background: "#fff", opacity: flash }} />
    </AbsoluteFill>
  );
};

const Trace = () => {
  const f = useCurrentFrame();
  const dur = s(2.5);
  const d = BOX.trace.drawer;
  const slide = tw(f, 0, 14, 0, 1, Easing.out(Easing.cubic));
  const push = tw(f, 4, dur, 0, 1, inOut);
  const cam: Cam = { x: mix(0, -330, push), y: mix(-100, -60, push), z: mix(-60, 260, push), rx: 8, ry: mix(4.8, -16, push), k: 0.66 };
  const sweep = tw(f, 18, 44);
  return (
    <Whip dur={dur} noIn>
      <Stage />
      <Display src="discover" cam={cam}>
        <div style={{ position: "absolute", inset: 0, borderRadius: 26, background: "rgba(6,6,7,.62)", backdropFilter: "blur(5px)", opacity: slide }} />
        <div style={{ position: "absolute", left: d.x, top: d.y, width: d.w, height: d.h, transform: `translateX(${(1 - slide) * 560}px) translateZ(${slide * 70}px)`, transformStyle: "preserve-3d" }}>
          <Img src={staticFile("shots/trace.png")} style={{ position: "absolute", left: -d.x, top: 0, width: 1920, height: 1080, clipPath: `inset(0 0 0 ${d.x}px)`, borderRadius: 26 }} />
          {/* the five retrieval sources: where this shopper's look-alikes ranked the pick */}
          <div style={{
            position: "absolute", left: 12, top: 282, width: d.w - 22, height: 130, borderRadius: 12, opacity: tw(f, 14, 20),
            boxShadow: `0 0 0 2px ${TEAL}dd, 0 0 50px ${TEAL}77`,
            background: `linear-gradient(90deg, transparent ${sweep * 120 - 30}%, ${TEAL}40 ${sweep * 120 - 10}%, transparent ${sweep * 120 + 10}%)`,
            transform: "translateZ(30px)",
          }} />
        </div>
      </Display>
      <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(6,6,7,.95) 0%, rgba(6,6,7,.8) 34%, transparent 56%)", opacity: tw(f, 6, 18) }} />
      <AbsoluteFill style={{ justifyContent: "center", paddingLeft: 120 }}>
        <Words text="Trace hidden buyer patterns." at={8} out={dur - 9} size={100} style={{ width: 780 }} />
        <div style={{ marginTop: 26 }}>
          <Words text="Five models, one ranker, every number shown." at={16} out={dur - 9} size={30} serif={false} color={MUTED} stagger={1.2} style={{ width: 700 }} />
        </div>
      </AbsoluteFill>
    </Whip>
  );
};

const Prefs = () => {
  const f = useCurrentFrame();
  const dur = s(2.5);
  const P = BOX.preferences;
  const click = 49; // 2.05 s: CLICKS[1] in music.py
  const cur = useClick(f, [700, 960], center(P.apply), 20, click);
  const zoom = tw(f, click + 2, dur, 0, 1, Easing.in(Easing.cubic)); // dive into the button, out into the feed
  const cam: Cam = { rx: 9, ry: mix(-12, -3, tw(f, 0, dur)), z: -40 + zoom * 1300, x: -zoom * 420, y: -100 - zoom * 260 };
  return (
    <Whip dur={dur} noOut>
      <Stage />
      <Display src="preferences" cam={cam} opacity={1 - tw(f, dur - 5, dur)}>
        <Lift src="preferences" box={P.panel} z={tw(f, 6, 22, 0, 120)} glow={tw(f, 14, 24, 0, 0.35)} radius={20} />
        <Lift src="preferences" box={P.textarea} z={tw(f, 2, 16, 0, 60)} radius={14} />
        <Ripple x={center(P.apply)[0]} y={center(P.apply)[1]} f={f - click} size={520} z={180} />
        <Cursor x={cur.x} y={cur.y} press={cur.press} z={200} />
      </Display>
      <Caption text="Say what you want." dur={click} at={4} />
    </Whip>
  );
};

const Adapt = () => {
  const f = useCurrentFrame();
  const dur = s(2.5);
  const cam: Cam = { rx: 9, ry: mix(-8, 5, tw(f, 0, dur, 0, 1, Easing.linear)), z: mix(260, -40, tw(f, 0, 14)) };
  return (
    <Whip dur={dur} noIn>
      <Stage />
      <Display src="discover-prefs" cam={cam}>
        {BOX.discoverPrefs.map((b, i) => {
          const at = 4 + (i % 4) * 3 + Math.floor(i / 4) * 4;
          const p = tw(f, at, at + 12, 0, 1, Easing.out(Easing.back(1.2)));
          return (
            <div key={i}>
              <div style={{ position: "absolute", left: b.x, top: b.y, width: b.w, height: Math.min(b.h, 1080 - b.y), borderRadius: 18, background: "#17171a" }} />
              <Lift src="discover-prefs" box={b} z={30 + (1 - p) * 120} extra={`rotateY(${(1 - Math.min(1, p)) * 92}deg)`} glow={(1 - tw(f, at + 10, at + 22)) * 0.5 * Math.min(1, p)} />
            </div>
          );
        })}
      </Display>
      <Caption text="Watch predictions adapt live." dur={dur} at={6} />
    </Whip>
  );
};

const Light = () => {
  const f = useCurrentFrame();
  const dur = s(2.5);
  const click = 13; // 0.55 s: CLICKS[2] in music.py
  const tg = center(BOX.discover.toggle);
  const cur = useClick(f, [1500, 760], tg, 0, click);
  const wipe = tw(f, click + 1, click + 22, 0, 1, inOut);
  const cam: Cam = { rx: 10, ry: mix(9, -7, tw(f, 0, dur, 0, 1, Easing.linear)), z: mix(-40, 80, tw(f, 0, dur)) };
  return (
    <Whip dur={dur}>
      <Stage glow={1 + wipe * 0.6} />
      <Display src="discover" cam={cam}>
        <Img src={staticFile("shots/discover-light.png")} style={{ position: "absolute", width: 1920, height: 1080, borderRadius: 26, clipPath: `circle(${wipe * 2300}px at ${tg[0]}px ${tg[1]}px)` }} />
        {BOX.discoverLight.map((b, i) => <Lift key={i} src="discover-light" box={b} z={tw(f, 32 + i * 1.5, 46 + i * 1.5, 0, 80)} />)}
        <Ripple x={tg[0]} y={tg[1]} f={f - click} size={600} color={AMBER} />
        <Cursor x={cur.x} y={cur.y} press={cur.press} />
      </Display>
      <Caption text="Light or dark. Your call." dur={dur} at={8} />
    </Whip>
  );
};

const Evaluation = () => {
  const f = useCurrentFrame();
  const dur = s(2.5);
  const page = BOX["evaluation-full"];
  const target = page.headings.find((h) => h.text === "Model comparison")!.y - 90;
  const p = tw(f, 4, dur - 4, 0, 1, inOut);
  const cam: Cam = { rx: mix(20, 8, p), ry: mix(-14, 6, p), z: mix(-200, 40, p) };
  return (
    <Whip dur={dur} dir={-1}>
      <Stage />
      <ScrollDisplay src="evaluation-full" cam={cam} scroll={p * target} pageH={page.height} />
      <Caption text="Scored on data it never saw." dur={dur} at={5} />
    </Whip>
  );
};

const Simulation = () => {
  const f = useCurrentFrame();
  const dur = s(2.5);
  const page = BOX["simulation-full"];
  const target = page.headings.find((h) => h.text === "Hit rate per step")!.y - 70;
  const p = tw(f, 2, 26, 0, 1, inOut);
  const grow = tw(f, 18, 46, 0, 1, Easing.out(Easing.cubic));
  const cam: Cam = { rx: 10, ry: mix(12, -6, tw(f, 0, dur, 0, 1, Easing.linear)), z: mix(-120, 60, tw(f, 0, dur)) };
  return (
    <Whip dur={dur}>
      <Stage />
      <ScrollDisplay src="simulation-full" cam={cam} scroll={p * target} pageH={page.height}>
        {/* bars grow from the baseline: a card-coloured cover above them shrinks from the bottom up */}
        <div style={{ position: "absolute", left: 200, top: 772, width: 1520, height: (1 - grow) * 310, background: "#17171a" }} />
      </ScrollDisplay>
      <Caption text="Replay real shopping trips." dur={dur} at={5} />
    </Whip>
  );
};

const Docs = () => {
  const f = useCurrentFrame();
  const dur = s(2.5);
  const cam: Cam = { rx: mix(14, 8, tw(f, 0, dur)), ry: mix(-14, 4, tw(f, 0, dur, 0, 1, Easing.linear)), z: mix(-200, 60, tw(f, 0, dur)) };
  return (
    <Whip dur={dur} noOut>
      <Stage />
      <Display src="docs" cam={cam} opacity={1 - tw(f, dur - 6, dur)}>
        {BOX.docs.map((b, i) => <Lift key={i} src="docs" box={b} z={tw(f, 6 + i * 2.5, 20 + i * 2.5, 0, 70 + (i % 2) * 30)} glow={tw(f, 10 + i * 2.5, 20 + i * 2.5, 0, 0.2)} radius={16} />)}
      </Display>
      <Caption text="Every step, documented." dur={dur} at={5} />
    </Whip>
  );
};

export const LOGO = "M100 238 15 185l175-65 82 55 80-55 175 65-87 53M100 238l172-63 168 63-168 67ZM100 238l-85 57 175 60 82-50 80 50 175-60-87-57M100 325v110l172 70 168-70V325M272 305v200";
const WALL = ["home", "discover", "trace", "preferences", "discover-prefs", "discover-light", "evaluation", "simulation", "docs"];

const Outro = () => {
  const f = useCurrentFrame();
  const dur = s(7.5);
  const back = tw(f, 0, 40, 0, 1, Easing.out(Easing.cubic)); // camera pulls back from the wall
  const fold = tw(f, 40, 70, 0, 1, Easing.in(Easing.cubic)); // the wall folds into the mark
  const draw = tw(f, 52, 88, 0, 1, inOut);
  const end = tw(f, dur - 12, dur);
  return (
    <AbsoluteFill style={{ opacity: 1 - end }}>
      <Stage glow={1 + draw * 0.5} />
      <AbsoluteFill style={{ perspective: 2000 }}>
        <div style={{ position: "absolute", inset: 0, transformStyle: "preserve-3d", transform: `translateZ(${mix(900, -600, back)}px) rotateX(${mix(4, 14, back)}deg) rotateY(${mix(-6, 10, back) + f * 0.05}deg)` }}>
          {WALL.map((src, i) => {
            const col = (i % 3) - 1, row = Math.floor(i / 3) - 1;
            const k = 0.3 * (1 - fold);
            const x = col * 640 * (1 - fold), y = row * 380 * (1 - fold);
            return (
              <Img key={src} src={staticFile(`shots/${src}.png`)} style={{
                position: "absolute", left: 0, top: 0, width: 1920, height: 1080, borderRadius: 30, boxShadow: RIM,
                transform: `translate3d(${x}px, ${y}px, ${(Math.abs(col) + Math.abs(row)) * -80 * (1 - fold)}px) rotateZ(${fold * (col * 40 + row * 25)}deg) scale(${k + 0.001})`,
                transformOrigin: "50% 50%", opacity: 1 - tw(fold, 0.7, 1),
              }} />
            );
          })}
        </div>
      </AbsoluteFill>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
        <div style={{ position: "absolute", width: 900, height: 900, borderRadius: "50%", background: `radial-gradient(circle, ${TEAL}2a, ${AMBER}10 40%, transparent 70%)`, opacity: draw, transform: `scale(${0.6 + draw * 0.4})` }} />
        <svg viewBox="-9 32 560 560" width="200" height="200" fill="none" stroke={INK} strokeWidth="32" strokeLinecap="round" strokeLinejoin="round"
          style={{ position: "absolute", top: 250, filter: `drop-shadow(-14px 0 34px ${TEAL}88) drop-shadow(14px 0 34px ${AMBER}77)`, opacity: draw > 0 ? 1 : 0, transform: `scale(${0.85 + 0.15 * draw})` }}>
          <path d={LOGO} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - draw} />
        </svg>
        <div style={{ position: "absolute", top: 480 }}>
          <Words text="OnlyFinds" at={72} size={150} />
        </div>
        <div style={{ position: "absolute", top: 690 }}>
          <Words text="See behind the recommendation algorithm" at={84} size={40} serif={false} color={MUTED} stagger={2} />
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/* ---------------- timeline ---------------- */

const has = (name: string) => getStaticFiles().some((x) => x.name === name);
const SCENES: [number, number, () => ReactNode][] = [
  [T.hook, T.hero, Hook], [T.hero, T.data, Hero], [T.data, T.pick, Data], [T.pick, T.trace, Pick],
  [T.trace, T.prefs, Trace], [T.prefs, T.adapt, Prefs], [T.adapt, T.light, Adapt], [T.light, T.evaluation, Light],
  [T.evaluation, T.simulation, Evaluation], [T.simulation, T.docs, Simulation], [T.docs, T.outro, Docs], [T.outro, T.end, Outro],
];

export const Promo = () => (
  <AbsoluteFill style={{ background: "#000" }}>
    {SCENES.map(([a, b, Scene]) => (
      <Sequence key={a} from={s(a)} durationInFrames={s(b) - s(a)}><Scene /></Sequence>
    ))}
    {has("audio/music.mp3") && <Audio src={staticFile("audio/music.mp3")} />}
    {has("audio/vo.mp3") && <Audio src={staticFile("audio/vo.mp3")} />}
  </AbsoluteFill>
);
