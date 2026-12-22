import { Composition } from "remotion";
import { FPS, Promo, TOTAL } from "./Promo";
import { WALK_TOTAL, Walkthrough } from "./Walkthrough";

export const Root = () => (
  <>
    <Composition id="Promo" component={Promo} durationInFrames={TOTAL} fps={FPS} width={1920} height={1080} />
    <Composition id="Walkthrough" component={Walkthrough} durationInFrames={WALK_TOTAL} fps={FPS} width={1920} height={1080} />
  </>
);
