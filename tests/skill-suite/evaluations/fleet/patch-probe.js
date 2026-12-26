// Run as one Codex functions.exec cell. Standalone apply_patch can differ.
const dir = (await tools.exec_command({cmd: "mktemp -d"})).output.trim()
if (!/^\/tmp\/[\w.-]+$/.test(dir)) throw Error("Unexpected scratch path")
const file = dir + "/sample"
async function patch(body) {
  return tools.apply_patch("*** Begin Patch\n" + body + "\n*** End Patch")
}
async function read() {
  return (await tools.exec_command({cmd: "cat " + file})).output
}
const update = "*** Update File: " + file + "\n@@\n"
try {
  await patch("*** Add File: " + file + "\n+a\n+b")
  let error = ""
  try {
    await patch(update + "-a\n+first\n" + update + "-b\n+second")
  } catch (e) {
    error = String(e)
  }
  if (!error.includes("multiple operations target") || await read() !== "a\nb\n")
    throw Error("Historical wrapper rejection did not reproduce")
  await patch(update + "-a\n-b\n+first\n+second")
  if (await read() !== "first\nsecond\n") throw Error("Combined edit failed")
  text("Repeated path rejected without mutation. Combined edit passed.")
} finally {
  if (["a\nb\n", "first\nsecond\n"].includes(await read())) {
    await patch("*** Delete File: " + file)
    await tools.exec_command({cmd: "rmdir -- " + dir})
  }
}
