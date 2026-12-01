import asyncio
from pathlib import Path
import runpy
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]


def test_topic_grounding_workbench_creates_quotes_approves_and_fits_mobile():
    helper = runpy.run_path(str(ROOT / "tests/integration/test_workspace_navigation_ui.py"))
    screenshots = ROOT / ".local/quality-pilot/browser-c05"
    screenshots.mkdir(parents=True, exist_ok=True)
    opportunity_id, snapshot_id = str(uuid4()), str(uuid4())
    evidence_id, claim_id, brief_id = str(uuid4()), str(uuid4()), str(uuid4())
    excerpt = "Vector cache decisions require a measured invalidation budget."
    opportunity = {"id": opportunity_id, "status": "shortlisted", "canonical_topic": "Vector cache reliability",
                   "score_total": 82.5, "expires_at": "2099-01-01T00:00:00Z"}
    source = {
        "source": {"id": str(uuid4()), "status": "active", "canonical_url": "https://fixture.test/cache"},
        "snapshot": {"id": snapshot_id, "status": "usable", "content_hash": "a" * 64},
        "material_available": True,
        "material": {"title": "Synthetic cache note", "author": "Fixture", "language": "en-US",
                     "excerpt": excerpt},
        "effective_rights": {"id": str(uuid4()), "status": "verified"},
    }
    briefs = []
    calls = []
    current_brief = None

    async def exercise():
        nonlocal current_brief
        async with async_playwright() as runtime:
            async with helper["console"](runtime) as (page, other_calls):
                async def opportunities(route):
                    request = route.request
                    path = urlsplit(request.url).path
                    calls.append((request.method, path, request.post_data_json if request.method == "POST" else None,
                                  dict(request.headers)))
                    await route.fulfill(json={"data": {"items": [opportunity], "total": 1,
                                                       "offset": 0, "limit": 100}})

                async def source_library(route):
                    request = route.request
                    path = urlsplit(request.url).path
                    calls.append((request.method, path, None, dict(request.headers)))
                    await route.fulfill(json={"data": {"items": [source], "total": 1,
                                                       "offset": 0, "limit": 200}})

                async def topic_briefs(route):
                    nonlocal current_brief
                    request = route.request
                    path = urlsplit(request.url).path
                    body = request.post_data_json if request.method == "POST" else None
                    calls.append((request.method, path, body, dict(request.headers)))
                    if request.method == "GET":
                        await route.fulfill(json={"data": {"items": briefs.copy(), "total": len(briefs),
                                                           "offset": 0, "limit": 100}})
                        return
                    if path == "/internal/topic-briefs":
                        content = body["content"]
                        current_brief = {
                            "id": brief_id, "org_id": str(uuid4()), "opportunity_id": opportunity_id,
                            "status": "draft", "version_no": 1,
                            "problem": content["problem_statement"],
                            "problem_statement": content["problem_statement"],
                            "locales": content["locales"], "markets": content["markets"],
                            "canonical_topic": opportunity["canonical_topic"],
                            "core_claims": content["core_claims"],
                            "claim_specs": [{"claim_key": item["claim_key"], "statement": item["statement"],
                                             "evidence_plan_refs": item["evidence_plan_keys"]}
                                            for item in content["core_claims"]],
                            "claim_ids": [], "evidence_plan": content["evidence_plan"],
                            "created_by": str(uuid4()), "grounding_revision": 0,
                        }
                        briefs.insert(0, current_brief)
                        await route.fulfill(json={"data": {"brief": current_brief}})
                        return
                    if path.endswith(":ground"):
                        assert "locator" not in body["evidence"][0]
                        assert "evidence_id" not in body["evidence"][0]
                        assert body["evidence"][0]["quote"] == excerpt
                        assert body["evidence"][0]["occurrence"] == 0
                        current_brief["core_claims"][0]["knowledge_claim_id"] = claim_id
                        current_brief["claim_specs"][0]["knowledge_claim_id"] = claim_id
                        current_brief["claim_ids"] = [claim_id]
                        current_brief["evidence_plan"][0]["evidence_refs"] = [evidence_id]
                        current_brief["grounding_revision"] = 1
                        current_brief["grounding_package_id"] = str(uuid4())
                        current_brief["grounding_content_hash"] = "b" * 64
                        current_brief["grounding_snapshot"] = {"evidence": [{
                            "claim_key": "claim-1", "plan_key": "plan-1", "evidence_id": evidence_id,
                            "source_snapshot_id": snapshot_id, "rights_record_version_id": source["effective_rights"]["id"],
                            "quote_hash": "c" * 64, "locator": f"excerpt:chars:0-{len(excerpt)}",
                        }]}
                        await route.fulfill(json={"data": {"brief": current_brief,
                                                             "grounding_snapshot": current_brief["grounding_snapshot"]}})
                        return
                    if path.endswith("/approve"):
                        current_brief["status"] = "approved"
                        await route.fulfill(json={"data": {"brief": current_brief}})
                        return
                    await route.fulfill(status=404, json={"detail": {"message": "Unexpected C05 brief request"}})

                await page.route("**/internal/topic-opportunities**", opportunities)
                await page.route("**/internal/topic-briefs**", topic_briefs)
                await page.route("**/v1/topic-briefs/**", topic_briefs)
                await page.route("**/internal/content/sources**", source_library)
                await page.evaluate("showView('sources')")
                await page.locator("#topicGroundingPanel [data-grounding-create]").wait_for()
                form = page.locator("[data-grounding-create]")
                await form.locator("[name=opportunity_id]").select_option(opportunity_id)
                await form.locator("[name=audience_role]").fill("Backend engineer")
                await form.locator("[name=experience_level]").fill("Production experience")
                await form.locator("[name=job_to_be_done]").fill("evaluate cache invalidation")
                await form.locator("[name=problem_statement]").fill("How should teams bound invalidation cost?")
                await form.locator("[name=original_angle]").fill("Compare invalidation strategies by recovery budget.")
                await form.locator("[name=claim_key]").fill("claim-1")
                await form.locator("[name=statement]").fill("Cache decisions require an explicit invalidation budget.")
                validity = await form.evaluate("f=>({valid:f.checkValidity(),invalid:Array.from(f.elements).filter(e=>e.willValidate&&!e.checkValidity()).map(e=>({name:e.name,value:e.value,required:e.required}))})")
                assert validity["valid"], f"invalid create form: {validity}"
                await form.locator("[type=submit]").click()
                await page.locator("[data-grounding-briefs] .grounding-brief-row").wait_for(timeout=10000)
                await page.locator("[data-grounding-open]").click()
                citation = page.locator(".grounding-citation").first
                await citation.locator("[data-citation-source]").select_option(snapshot_id)
                excerpt_box = citation.locator("[data-citation-excerpt]")
                await excerpt_box.evaluate("(element, length) => { element.focus(); element.setSelectionRange(0, length); }", len(excerpt))
                await citation.locator("[data-use-selection]").click()
                assert await citation.locator("[data-citation-quote]").input_value() == excerpt
                await page.locator("[data-grounding-submit] [type=submit]").click()
                await page.wait_for_timeout(1000)
                if not await page.evaluate("document.querySelector('[data-grounding-detail]')?.textContent.includes('excerpt:chars:0-')"):
                    status = await page.locator("[data-grounding-status]").inner_text()
                    raise AssertionError(f"grounding did not render; status={status!r}; calls={[(method, path, body) for method, path, body, _ in calls]}")

                await page.set_viewport_size({"width": 1440, "height": 1000})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                await page.screenshot(path=str(screenshots / "topic-grounding-desktop.png"), full_page=True)
                await page.set_viewport_size({"width": 390, "height": 844})
                assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                await page.screenshot(path=str(screenshots / "topic-grounding-mobile.png"), full_page=True)

                await page.locator("[data-grounding-approve]").click()
                await page.wait_for_function("document.querySelector('[data-grounding-detail]')?.textContent.includes('已批准')", timeout=10000)
                ground_call = next(row for row in calls if row[1].endswith(":ground"))
                approve_call = next(row for row in calls if row[1].endswith("/approve"))
                assert ground_call[3].get("x-actor-type") == "user" and ground_call[3].get("idempotency-key")
                assert approve_call[3].get("x-actor-type") == "user" and approve_call[3].get("if-match") == '"1"'
                assert not any("publish" in path or "delivery" in path for _, path, _, _ in calls)
                assert all(host in {"fixture.test", "127.0.0.1", "localhost"} for _, _, host in other_calls)

    asyncio.run(exercise())
