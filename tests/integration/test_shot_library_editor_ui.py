import asyncio
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web-console/src"


def test_shot_role_editor_defaults_layout_binding_and_export_payload():
    calls = []
    image_calls = []
    html = """<!doctype html><html><body>
      <div id="defaults"></div><div id="card"></div><h2 id="modalTitle"></h2>
      <div id="modalBody"></div><button id="confirmModal"></button><div id="modalBackdrop"></div>
      <script>
        window.workspaceImageAssets=[{asset_id:'asset-1',alt:'第一张配图'},{asset_id:'asset-2',alt:'第二张配图'},{asset_id:'asset-3',alt:'第三张配图'}];
        window.state={settings:{apiBase:'http://fixture.test'},contents:[{id:'draft-v01',title:'Shot library draft',status:'review',
          variants:[{platform:'TikTok',title:'Shot library draft',body:'A bounded synthetic example.',storyboard:[
            {on_screen:'具体问题？',subtitle:'先描述现象。',voiceover:'',visual_prompt:'问题进入',duration_seconds:5,motion_layout:'statement',motion_items:[]},
            {on_screen:'过程',subtitle:'按顺序检查。',voiceover:'',visual_prompt:'主体沿路径移动',duration_seconds:5,motion_layout:'process',motion_items:['收集','核对']},
            {on_screen:'如何验证？',subtitle:'回到可验证的动作。',voiceover:'',visual_prompt:'回到中心',duration_seconds:5,motion_layout:'statement',motion_items:[]}
          ]}]}]};
        let state=window.state,modalMode='';
        window.esc=value=>String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
            window.save=()=>true;window.syncState=async()=>true;window.toast=value=>window.lastToast=value;
        function save(){return window.save()} async function syncState(){return window.syncState()} function toast(value){window.toast(value)}
        function closeModal(){}
      </script>
      <script src="/assets/creative-studio-controls.js"></script>
      <script>
        addCreativeStudioControls(document.querySelector('#defaults'));
        window.defaultOptions=readCreativeStudioOptions();
        decorateCreativePlan(document.querySelector('#card'),state.contents[0]);
      </script>
    </body></html>"""

    async def exercise():
        async with async_playwright() as runtime:
            browser = await runtime.chromium.launch(headless=True)
            page = await browser.new_page()

            async def route(request):
                parsed = urlsplit(request.request.url)
                if parsed.hostname != "fixture.test":
                    await request.abort("blockedbyclient")
                    return
                if parsed.path == "/":
                    await request.fulfill(body=html, content_type="text/html")
                    return
                if parsed.path.startswith("/assets/"):
                    path = WEB / parsed.path.removeprefix("/")
                    await request.fulfill(path=str(path))
                    return
                if parsed.path == "/internal/content/studio:assemble-motion-video" and request.request.method == "POST":
                    payload = request.request.post_data_json
                    calls.append(payload)
                    serial = f"{len(calls):012x}"
                    version = f"studio-{serial}-{payload['orientation']}"
                    await request.fulfill(json={"data": {"version_id":version,"parent_version_id":payload.get("parent_version_id"),
                        "output_path": f"C:/media/{version}.mp4", "preview_url": f"/internal/content/studio/videos/{version}.mp4",
                        "duration_seconds": sum(scene["duration_seconds"] for scene in payload["scenes"]), "orientation": payload["orientation"],
                        "primary_locale": payload["primary_locale"], "secondary_locale": payload["secondary_locale"],
                        "width":1920 if payload["orientation"]=="landscape" else 1080,"height":1080 if payload["orientation"]=="landscape" else 1920,
                        "production_method":"animated_motion_graphics","output_sha256":"0123456789abcdef","template_version":"continuous-subject-v4",
                        "rendered_scene_count":len(payload["scenes"]),"reused_scene_count":0,"scene_ids":[row["scene_id"] for row in payload["scenes"]],
                        "bilingual_subtitles": payload["secondary_locale"] is not None, "audio_present": False,
                        "technical_qa":{"status":"passed","observed":{"width":1920 if payload["orientation"]=="landscape" else 1080,"height":1080 if payload["orientation"]=="landscape" else 1920,"frame_rate":30,"duration_seconds":sum(scene["duration_seconds"] for scene in payload["scenes"]),"audio_stream_count":0},"findings":[]}}, "status": "ok"})
                    return
                if parsed.path == "/internal/content/studio:assemble-video" and request.request.method == "POST":
                    payload = request.request.post_data_json
                    image_calls.append(payload)
                    serial = f"{len(calls)+len(image_calls):012x}"
                    version = f"studio-{serial}-{payload['orientation']}"
                    fail_qa = await page.evaluate("()=>{if(!window.failQaNext)return false;window.failQaNext=false;return true}")
                    technical_qa = {"status":"failed","observed":{"width":1080,"height":1920,"frame_rate":24,"duration_seconds":12,"audio_stream_count":0},"findings":[{"code":"VIDEO_PROFILE_MISMATCH"}]} if fail_qa else {"status":"passed","observed":{"width":1920 if payload["orientation"]=="landscape" else 1080,"height":1080 if payload["orientation"]=="landscape" else 1920,"frame_rate":30,"duration_seconds":sum(payload["scene_durations"]),"audio_stream_count":0},"findings":[]}
                    await request.fulfill(json={"data":{"version_id":version,"parent_version_id":payload.get("parent_version_id"),
                        "output_path":f"C:/media/{version}.mp4","preview_url":f"/internal/content/studio/videos/{version}.mp4",
                        "orientation":payload["orientation"],"width":1920 if payload["orientation"]=="landscape" else 1080,
                        "height":1080 if payload["orientation"]=="landscape" else 1920,"duration_seconds":sum(payload["scene_durations"]),
                        "production_method":"captioned_image_sequence","primary_locale":payload["primary_locale"],
                        "secondary_locale":payload.get("secondary_locale"),"bilingual_subtitles":bool(payload.get("secondary_captions")),
                        "audio_present":False,"output_sha256":"fedcba9876543210","template_version":"captioned-image-sequence-v1",
                        "scene_ids":payload["scene_ids"],"technical_qa":technical_qa},"status":"ok"})
                    return
                await request.fulfill(json={"data": {}, "status": "ok"})

            await page.route("**/*", route)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            try:
                await page.goto("http://fixture.test/")
                assert await page.evaluate("window.defaultOptions.video_style") == "motion_graphics"
                assert await page.evaluate("window.defaultOptions.video_duration") == 45
                assert await page.evaluate("window.defaultOptions.narration_mode") == "none"
                assert await page.evaluate("window.defaultOptions.bilingual_subtitles") is False
                toggle=page.locator("#creativeBilingualSubtitles")
                assert not await toggle.is_checked()
                await page.locator("#creativeVideoStyle").select_option("screen_recording")
                assert await toggle.is_disabled()
                await page.locator("#creativeVideoStyle").select_option("motion_graphics")
                assert not await toggle.is_disabled()

                await page.locator("[data-creative-plan]").click()
                scenes = page.locator("[data-motion-scene]")
                assert await scenes.nth(0).locator("[data-shot-type]").input_value() == "hook"
                assert await scenes.nth(1).locator("[data-shot-type]").input_value() == "process"
                assert await scenes.nth(2).locator("[data-shot-type]").input_value() == "close"

                second = scenes.nth(1)
                await page.locator("#modalBody details").nth(1).locator("summary").click()
                await second.locator("[data-shot-type]").select_option("boundary")
                assert await second.locator("[data-motion-layout]").input_value() == "comparison"
                assert await second.locator("[data-motion-item]").nth(2).is_disabled()
                await second.locator("[data-motion-item]").nth(0).fill("可确认")
                await second.locator("[data-motion-item]").nth(1).fill("待确认")
                orientation=page.locator('[data-production-variant="0"] [data-video-orientation]')
                assert await orientation.input_value() == "vertical"
                await orientation.select_option("landscape")
                await page.locator('[data-production-variant="0"] [data-plan-motion]').click()
                await page.wait_for_function("window.__creativePlanItem?.variants[0]?.video?.assembly?.audio_present===false")
                assert await page.locator("[data-video-history] [data-video-version]").count() == 1

                assert calls and [scene["shot_type"] for scene in calls[0]["scenes"]] == ["hook", "boundary", "close"]
                assert calls[0]["scenes"][1]["layout"] == "comparison"
                assert calls[0]["orientation"] == "landscape" and calls[0]["secondary_locale"] is None
                saved = await page.evaluate("window.__creativePlanItem.variants[0].storyboard.map(row=>row.shot_type)")
                assert saved == ["hook", "boundary", "close"]

                await page.evaluate("window.__creativePlanItem.creativeBrief={bilingual_subtitles:true};window.__creativePlanItem.variants[0].locale='en-US'")
                await page.locator("[data-creative-plan]").click()
                bilingual_scenes=page.locator("[data-motion-scene]")
                assert await bilingual_scenes.nth(0).locator("[data-secondary-heading]").get_attribute("maxlength") == "60"
                for index in range(3):
                    if index:
                        await page.locator("#modalBody details").nth(index).locator("summary").click()
                    scene=bilingual_scenes.nth(index)
                    await scene.locator("[data-secondary-heading]").fill(f"标题翻译 {index+1}")
                    await scene.locator("[data-secondary-caption]").fill(f"补充翻译 {index+1}")
                await page.locator('[data-production-variant="0"] [data-video-orientation]').select_option("vertical")
                await page.locator('[data-production-variant="0"] [data-plan-motion]').click()
                await page.wait_for_function("window.__creativePlanItem?.variants[0]?.video?.assembly?.bilingual_subtitles===true")
                assert await page.locator("[data-video-history] [data-video-version]").count() == 2
                assert calls[1]["orientation"] == "vertical"
                assert calls[1]["primary_locale"] == "en-US" and calls[1]["secondary_locale"] == "zh-CN"
                assert all(scene["heading_secondary"] and scene["caption_secondary"] for scene in calls[1]["scenes"])
                translations=await page.evaluate("window.__creativePlanItem.variants[0].storyboard.map(row=>[row.on_screen_secondary,row.subtitle_secondary])")
                assert translations == [["标题翻译 1","补充翻译 1"],["标题翻译 2","补充翻译 2"],["标题翻译 3","补充翻译 3"]]
                first_version=await page.evaluate("window.__creativePlanItem.variants[0].video_versions[0].version_id")
                second_version=await page.evaluate("window.__creativePlanItem.variants[0].current_video_version_id")
                assert first_version != second_version
                assert await page.evaluate("window.__creativePlanItem.variants[0].video_versions.length") == 2

                await page.locator("[data-creative-plan]").click()
                assert await page.locator("[data-video-history] [data-video-version]").count() == 2
                for index in range(3):
                    if index:
                        await page.locator("#modalBody details").nth(index).locator("summary").click()
                    await page.locator('[data-production-scene]').nth(index).select_option(f"asset-{index+1}")
                await page.locator('[data-plan-video]').click()
                await page.wait_for_function("window.__creativePlanItem?.variants[0]?.video?.assembly?.production_method==='captioned_image_sequence'")
                assert await page.locator("[data-video-history] [data-video-version]").count() == 3
                assert image_calls[0]["scene_ids"] == ["scene-01","scene-02","scene-03"]
                assert image_calls[0]["parent_version_id"] == second_version
                assert await page.evaluate("window.__creativePlanItem.variants[0].video_versions.length") == 3

                await page.evaluate("window.__creativePlanItem.approval={approved:true};window.__creativePlanItem.status='ready'")
                await page.locator("[data-creative-plan]").click()
                assert await page.locator("[data-video-history] [data-video-version]").count() == 3
                await page.locator("[data-video-history] > summary").click()
                await page.locator(f'[data-select-video-version="{first_version}"]').click()
                await page.wait_for_function("expected => window.__creativePlanItem?.variants[0]?.current_video_version_id===expected", arg=first_version)
                assert await page.evaluate("window.__creativePlanItem.variants[0].video_versions.length") == 3
                assert await page.evaluate("window.__creativePlanItem.approval===undefined && window.__creativePlanItem.status==='review'")
                assert await page.evaluate("window.__creativePlanItem.variants[0].video.assembly.version_id") == first_version
                await page.evaluate("window.syncState=async()=>false;window.lastToast=''")
                second_button=page.locator(f'[data-select-video-version="{second_version}"]')
                await second_button.click()
                await page.wait_for_function("window.lastToast.length>0")
                assert await page.evaluate("window.__creativePlanItem.variants[0].current_video_version_id") == first_version
                await page.evaluate("window.syncState=async()=>true")
                current_before_failure=await page.evaluate("window.__creativePlanItem.variants[0].current_video_version_id")
                await page.evaluate("window.failQaNext=true;window.lastToast=''")
                await page.locator('[data-plan-video]').click()
                await page.wait_for_function("window.lastToast.length>0")
                assert len(image_calls) == 2
                assert "VIDEO_PROFILE_MISMATCH" in await page.evaluate("window.lastToast")
                assert await page.evaluate("window.__creativePlanItem.variants[0].video_versions.length") == 3
                assert await page.evaluate("window.__creativePlanItem.variants[0].current_video_version_id") == current_before_failure
                failed_note=await page.locator('[data-video-result]').inner_text()
                assert 'VIDEO_PROFILE_MISMATCH' in failed_note
                assert not errors, errors
            finally:
                await browser.close()

    asyncio.run(exercise())
