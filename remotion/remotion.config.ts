import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);

Config.setVideoConfig({
  codec: "h264",
  outputFormat: "mp4",
  crf: 20,
  pixelFormat: "yuv420p",
});

export default Config;