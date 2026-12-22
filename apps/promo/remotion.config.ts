import { Config } from "@remotion/cli/config";

// render with the installed Chrome instead of downloading a headless shell
Config.setBrowserExecutable(process.env.REMOTION_CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe");
Config.setChromeMode("chrome-for-testing");
// PNG frames: JPEG capture re-compresses UI text differently each frame, which reads as shimmer
Config.setVideoImageFormat("png");
