import { NextResponse } from "next/server";
import fs from "fs";
import path from "path";

const API_URL = process.env.API_URL || "http://dots-ocr-demo:7872/layout-parsing";

export async function POST(request: Request) {
  try {
    const body = await request.json();
    const {
      file, // base64 representation from client
      examplePath, // e.g., "/examples/complex/01.jpg"
      useLayoutDetection,
      promptLabel,
      useChartRecognition,
      useDocUnwarping,
      useDocOrientationClassify,
    } = body;

    let b64Image = "";

    // Resolve image data
    if (file) {
      b64Image = file;
    } else if (examplePath) {
      // Resolve path on disk under public/examples
      const relativePath = examplePath.startsWith("/")
        ? examplePath.slice(1)
        : examplePath;
      const targetPath = path.join(process.cwd(), "public", relativePath);

      if (!fs.existsSync(targetPath)) {
        return NextResponse.json(
          { error: `Example file not found: ${examplePath} at ${targetPath}` },
          { status: 404 }
        );
      }

      const fileBuffer = fs.readFileSync(targetPath);
      b64Image = fileBuffer.toString("base64");
    } else {
      return NextResponse.json(
        { error: "No image source provided (file or examplePath)" },
        { status: 400 }
      );
    }

    // Build payload matching backend pipeline expectations
    const payload = {
      file: b64Image,
      useLayoutDetection: !!useLayoutDetection,
      promptLabel: promptLabel,
      useChartRecognition: !!useChartRecognition,
      useDocUnwarping: !!useDocUnwarping,
      useDocOrientationClassify: !!useDocOrientationClassify,
    };

    console.log(`Forwarding layout-parsing request to API: ${API_URL}`);
    const response = await fetch(API_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`API returned status ${response.status}: ${errorText}`);
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error: any) {
    console.error("Error in parse handler:", error);
    return NextResponse.json(
      { error: error.message || "Failed to process parsing request" },
      { status: 500 }
    );
  }
}

