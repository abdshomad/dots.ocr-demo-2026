import { NextResponse } from "next/server";
import fs from "fs";
import path from "path";

export async function GET() {
  try {
    const examplesDir = path.join(process.cwd(), "public/examples");

    if (!fs.existsSync(examplesDir)) {
      console.warn("Examples directory not found at path:", examplesDir);
      return NextResponse.json({
        complex: [],
        targeted: [],
        spotting: [],
      });
    }

    const files = fs.readdirSync(examplesDir);
    const supported = [".png", ".jpg", ".jpeg", ".bmp", ".webp"];
    
    const complex: string[] = [];
    const targeted: string[] = [];
    const spotting: string[] = [];
    
    files.forEach((f) => {
      if (!supported.includes(path.extname(f).toLowerCase())) return;
      const name = f.toLowerCase();
      if (name.includes("scene") || name.includes("general_qa")) {
        spotting.push(`/examples/${f}`);
      } else if (name.includes("formula") || name.includes("table") || name.includes("svg")) {
        targeted.push(`/examples/${f}`);
      } else {
        complex.push(`/examples/${f}`);
      }
    });

    return NextResponse.json({
      complex,
      targeted,
      spotting,
    });
  } catch (error) {
    console.error("Error reading examples:", error);
    return NextResponse.json({ error: "Failed to read examples" }, { status: 500 });
  }
}

