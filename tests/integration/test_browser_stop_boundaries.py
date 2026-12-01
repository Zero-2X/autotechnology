import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from adapters.xiaohongshu.browser import XiaohongshuDraftPreparer
from adapters.xiaohongshu.inbox import XiaohongshuInboxOperator
from modules.operations import OperationsPolicyStore
from modules.operations.account_health import ensure_browser_action, OperationBlocked


def runner(name):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).resolve().parents[2]/'scripts'/name)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def test_generic_submit_rechecks_after_waiting_for_the_control(tmp_path):
    module=runner('open-platform-session.py')
    policy=OperationsPolicyStore(tmp_path/'.local/operations-policy.json');policy.replace(policy.get())
    click=AsyncMock()
    async def ready():policy.update_stop(paused=True,reason='等待按钮时停止');return True
    control=SimpleNamespace(is_visible=AsyncMock(return_value=True),is_enabled=ready,click=click)
    locators=SimpleNamespace(count=AsyncMock(return_value=1),nth=lambda _:control)
    page=SimpleNamespace(locator=lambda _:locators)
    with pytest.raises(OperationBlocked):
        asyncio.run(module._submit_first(page,['button'],before_click=lambda:ensure_browser_action(tmp_path,'acct','publish',development_direct=True)))
    click.assert_not_called()


def test_xhs_publish_rechecks_after_control_selection(tmp_path):
    policy=OperationsPolicyStore(tmp_path/'.local/operations-policy.json');policy.replace({**policy.get(),'allow_browser_submit':True})
    click=AsyncMock()
    async def enabled():policy.update_stop(paused=True,reason='控件选择期间停止');return True
    control=SimpleNamespace(count=AsyncMock(return_value=1),is_visible=AsyncMock(return_value=True),is_enabled=enabled,inner_text=AsyncMock(return_value='发布'),click=click)
    page=SimpleNamespace(url='https://creator.xiaohongshu.com/publish/publish',get_by_role=lambda *a,**kw:control,locator=lambda _:control)
    with pytest.raises(OperationBlocked):
        asyncio.run(XiaohongshuDraftPreparer().submit_publish(page=page,before_click=lambda:ensure_browser_action(tmp_path,'acct','publish')))
    click.assert_not_called()


def test_xhs_reply_rechecks_after_text_preparation(tmp_path,monkeypatch):
    policy=OperationsPolicyStore(tmp_path/'.local/operations-policy.json');policy.replace({**policy.get(),'allow_browser_reply':True})
    click=AsyncMock()
    async def fill(text):policy.update_stop(paused=True,reason='填入回复时停止')
    box=SimpleNamespace(fill=fill,input_value=AsyncMock(return_value='fixture'))
    button=SimpleNamespace(click=click)
    operator=XiaohongshuInboxOperator()
    monkeypatch.setattr(operator,'_unique_visible',AsyncMock(side_effect=[box,button]))
    page=SimpleNamespace(url='https://creator.xiaohongshu.com/interaction',locator=lambda _:SimpleNamespace(count=AsyncMock(return_value=1)))
    with pytest.raises(OperationBlocked):
        asyncio.run(operator.reply(page=page,external_id='message-1',text='fixture',send=True,risk='low',before_send=lambda:ensure_browser_action(tmp_path,'acct','reply')))
    click.assert_not_called()


def test_reused_xhs_worker_respects_pause_after_scan_before_reply(tmp_path,monkeypatch):
    module=runner('open-xhs-session.py')
    policy=OperationsPolicyStore(tmp_path/'.local/operations-policy.json');policy.replace({**policy.get(),'allow_browser_reply':True})
    async def scan(**kw):policy.update_stop(paused=True,reason='扫描后收到停止');return {'status':'inbox_scanned','messages':[]}
    clicked=[]
    async def reply(**kw):await kw['before_send']();clicked.append(True);return {'status':'reply_submitted'}
    monkeypatch.setattr(module,'XiaohongshuInboxOperator',lambda:SimpleNamespace(scan=scan,reply=reply))
    monkeypatch.setattr(module,'select_inbox',AsyncMock(return_value={'status':'inbox_ready'}))
    monkeypatch.setattr(module,'browser_action_enabled',lambda name:True)
    job=tmp_path/'job.json';job.write_text(json.dumps({'message_id':'message-1','reply':'fixture','send':True,'risk':'low','operations_policy_revision':1}))
    page=SimpleNamespace(url='https://creator.xiaohongshu.com/interaction')
    asyncio.run(module.handle_inbox(page,tmp_path,'acct',str(job),'job'))
    assert not clicked
    assert module._job_status(tmp_path,'job')=='inbox_needs_operator'


def test_platform_notice_ignores_quoted_user_content():
    from playwright.async_api import async_playwright
    from modules.operations.account_health import platform_risk_notice
    async def exercise():
        async with async_playwright() as runtime:
            browser=await runtime.chromium.launch(headless=True)
            page=await browser.new_page()
            await page.set_content('<textarea>账号被限制</textarea><div contenteditable="true">操作太频繁</div><div class="comment-item-1"><span>检测到自动发布</span></div><div class="video-desc"><span>账号存在异常</span></div>')
            assert not await platform_risk_notice(page)
            await page.evaluate("document.body.insertAdjacentHTML('beforeend','<div role=alert>账号被限制，请检查当前账号</div>')")
            assert await platform_risk_notice(page)
            await browser.close()
    asyncio.run(exercise())
