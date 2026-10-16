# AI Content Workflow: image generation

For image assets in this repository, use the Codex session's built-in `image_gen` tool. This is a required workflow choice. Do not call an image API, proxy, CLI image generator, or another provider as a fallback.

Prefer GPT Image 2.5 when the built-in tool exposes a model selector: use `gpt-image-2.5-flare` for new editorial images and `gpt-image-2.5-sunburst` for precision edits. The current built-in tool may expose only a prompt. In that case, generate with the built-in tool and record the model as unconfirmed; never label the result GPT Image 2.5 without tool evidence.

The web console may create image prompts and temporary SVG placeholders. It must not send image generation requests. Generate each requested platform image in Codex, copy the selected output from `$CODEX_HOME/generated_images` into the workspace or import it into the draft, then visually inspect it. Mark an imported image as Codex-generated only when its origin is known; keep image provenance distinct from text model metadata. If the built-in tool is unavailable, leave the image request pending and report that limitation.

Text generation may continue through the configured server-side model API. Platform publishing still requires the existing review, authorization, and delivery checks.

# Video production preference

For new videos, default to subtitle-led motion graphics with no narration or music, targeting about 45 seconds unless the user specifies another duration. Use continuous subject movement, readable captions, varied compositions, and motivated zooms or transitions. Do not use repeated full-screen page wipes or a simple sequence of still images as the default. The user explicitly preferred the Jev motion treatment and requested longer, smoother, more varied shots.

Code-native Canvas/vector animation is motion graphics, not an AI-generated raster image or generated live-action video. Preserve that distinction in provenance. If raster assets are needed, the mandatory Codex built-in ImageGen rule above still applies. Preserve previous video versions and imported audio when revising a draft; do not publish a new cut merely because it was rendered.
