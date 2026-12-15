import { execSync } from "node:child_process";
import path from "node:path";

export default function globalSetup() {
  const repo = path.resolve(__dirname, "../../../..");
  execSync("uv run python services/api/tests/e2e_seed.py", { cwd: repo, stdio: "inherit" });
}
