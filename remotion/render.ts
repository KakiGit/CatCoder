import { render, RenderMediaOnProgress } from "@remotion/renderer";
import { bundle } from "@remotion/bundler";
import path from "path";
import fs from "fs";

interface RenderOptions {
  sessionId: string;
  videoPath: string;
  webpageFramesPath?: string;
  opencodeLogPath?: string;
  outputPath?: string;
  durationInSeconds?: number;
}

interface WebpageFrame {
  timestamp: string;
  frame_number: number;
  filename: string;
  code_hash: string | null;
}

interface OpencodeInteraction {
  timestamp: string;
  request: {
    prompt: string;
    context: Record<string, unknown>;
  };
  response: {
    content: string;
    code_changes: string | null;
  };
}

async function loadJsonFile<T>(filePath: string): Promise<T | null> {
  try {
    if (fs.existsSync(filePath)) {
      const content = fs.readFileSync(filePath, "utf-8");
      return JSON.parse(content) as T;
    }
  } catch (error) {
    console.warn(`Failed to load ${filePath}:`, error);
  }
  return null;
}

async function renderSessionVideo(options: RenderOptions): Promise<string> {
  const {
    sessionId,
    videoPath,
    webpageFramesPath,
    opencodeLogPath,
    outputPath,
    durationInSeconds = 10,
  } = options;

  console.log(`Rendering session video for: ${sessionId}`);

  const webpageFrames = webpageFramesPath
    ? await loadJsonFile<WebpageFrame[]>(webpageFramesPath)
    : [];

  const opencodeLog = opencodeLogPath
    ? await loadJsonFile<OpencodeInteraction[]>(opencodeLogPath)
    : [];

  console.log(`Loaded ${webpageFrames?.length || 0} webpage frames`);
  console.log(`Loaded ${opencodeLog?.length || 0} opencode interactions`);

  const entryPoint = path.join(__dirname, "src", "index.ts");
  console.log(`Bundling from: ${entryPoint}`);

  const bundled = await bundle({
    entryPoint,
  });

  console.log("Bundle complete, starting render...");

  const finalOutputPath = outputPath || `./output/${sessionId}.mp4`;
  const outputDir = path.dirname(finalOutputPath);

  if (!fs.existsSync(outputDir)) {
    fs.mkdirSync(outputDir, { recursive: true });
  }

  const durationInFrames = durationInSeconds * 30;

  const onProgress: RenderMediaOnProgress = (progress) => {
    console.log(
      `Rendering: ${Math.round(progress.progress * 100)}% (frame ${progress.frame} / ${durationInFrames})`
    );
  };

  await render({
    serveUrl: bundled,
    compositionId: "SessionVideo",
    outputLocation: finalOutputPath,
    inputProps: {
      sessionId,
      videoPath: videoPath,
      webpageFrames: webpageFrames || [],
      opencodeLog: opencodeLog || [],
      durationInSeconds,
    },
    frameRange: [0, durationInFrames - 1],
    fps: 30,
    width: 1920,
    height: 1080,
    onProgress,
  });

  console.log(`Rendered successfully: ${finalOutputPath}`);
  return finalOutputPath;
}

async function batchRender(sessionIds: string[], baseWorkspacePath: string): Promise<void> {
  for (const sessionId of sessionIds) {
    const sessionPath = path.join(baseWorkspacePath, sessionId);
    const videoPath = path.join(sessionPath, "cam_video.mp4");
    const framesPath = path.join(sessionPath, "webpage_frames.json");
    const logPath = path.join(sessionPath, "opencode_log.json");
    const outputPath = path.join(sessionPath, "remotion.mp4");

    try {
      await renderSessionVideo({
        sessionId,
        videoPath,
        webpageFramesPath: framesPath,
        opencodeLogPath: logPath,
        outputPath,
        durationInSeconds: 60,
      });
    } catch (error) {
      console.error(`Failed to render session ${sessionId}:`, error);
    }
  }
}

async function main() {
  const args = process.argv.slice(2);

  if (args.length === 0) {
    console.log("Usage: npx tsx render.ts <sessionId> [outputPath] [videoPath] [framesPath] [logPath]");
    console.log("       npx tsx render.ts --batch <sessionIdsFile> <workspacePath>");
    process.exit(1);
  }

  if (args[0] === "--batch") {
    const sessionIdsFile = args[1];
    const workspacePath = args[2] || "./workspace";

    const content = fs.readFileSync(sessionIdsFile, "utf-8");
    const sessionIds = content.split("\n").filter((id) => id.trim());

    await batchRender(sessionIds, workspacePath);
    return;
  }

  const sessionId = args[0];
  const outputPath = args[1] || `./output/${sessionId}.mp4`;
  const videoPath = args[2] || "";
  const framesPath = args[3];
  const logPath = args[4];

  await renderSessionVideo({
    sessionId,
    videoPath,
    webpageFramesPath: framesPath,
    opencodeLogPath: logPath,
    outputPath,
    durationInSeconds: 60,
  });
}

main().catch((error) => {
  console.error("Render failed:", error);
  process.exit(1);
});

export { renderSessionVideo, batchRender };