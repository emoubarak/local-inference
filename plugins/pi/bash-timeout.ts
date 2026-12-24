// pi extension: a default timeout for the bash tool, which has none. A command that never returns otherwise hangs a
// local model's session for hours. A timeout given by the model is kept. PI_BASH_TIMEOUT_S=0 disables (default 120).
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent"
import { isToolCallEventType } from "@earendil-works/pi-coding-agent"

const DEFAULT_S = Number(process.env.PI_BASH_TIMEOUT_S ?? "120")

export default function (pi: ExtensionAPI) {
  if (!(DEFAULT_S > 0)) return
  pi.on("tool_call", async (event) => {
    if (!isToolCallEventType("bash", event)) return
    const t = event.input.timeout
    if (typeof t !== "number" || !(t > 0)) event.input.timeout = DEFAULT_S
  })
}
