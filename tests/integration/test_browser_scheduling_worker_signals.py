import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT=Path(__file__).resolve().parents[2]


def script(name):
    spec=importlib.util.spec_from_file_location('scheduling_'+name,ROOT/'scripts'/f'{name}.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('fails',[False,True])
def test_platform_closed_signal_requires_successful_context_close(tmp_path,monkeypatch,fails):
    module=script('open-platform-session');writes=[]
    class Context:
        closed=False
        async def close(self):
            if fails:raise OSError('Synthetic close failure')
            self.closed=True
    context=Context()
    def write(*args):
        assert context.closed
        writes.append(args[2])
    monkeypatch.setattr(module,'_write_status',write)
    args=SimpleNamespace(target='publish',platform='X',job_id='fixture-job')
    if fails:
        with pytest.raises(OSError):asyncio.run(module._close_publishing_context(context,args,tmp_path))
        assert not writes
    else:
        asyncio.run(module._close_publishing_context(context,args,tmp_path))
        assert writes==[{'browser_context_closed':True}]


@pytest.mark.parametrize('outcome',['publish_submitted','submitted_unknown','verification_required','draft_prepared','failed'])
def test_reused_xhs_worker_only_finishes_capacity_after_publish_operation(tmp_path,monkeypatch,outcome):
    module=script('open-xhs-session');writes=[]
    path=tmp_path/'job.json';path.write_text(json.dumps({'job_id':'job','account_key':'a','content_id':'content'}),encoding='utf-8')
    monkeypatch.setattr(module,'_job_status',lambda *args:None)
    monkeypatch.setattr(module,'session_dir',lambda *args:tmp_path)
    monkeypatch.setattr(module,'check_directory',lambda *args,**kwargs:None)
    monkeypatch.setattr(module,'ensure_browser_action',lambda *args,**kwargs:{'revision':1})
    async def url(*args):return 'https://creator.xiaohongshu.com/'
    async def unsaved(*args):return False
    async def prepare(*args,**kwargs):return outcome
    monkeypatch.setattr(module,'session_url',url)
    monkeypatch.setattr(module,'has_unsaved_publish_content',unsaved)
    monkeypatch.setattr(module,'prepare_publish',prepare)
    monkeypatch.setattr(module,'update_job',lambda *args,**kwargs:writes.append(kwargs))
    class Page:
        async def goto(self,*args,**kwargs):pass
    result=asyncio.run(module.handle_command(Page(),tmp_path,'a',{'job_id':'job','target':'publish','job_path':str(path),'auto_publish':True}))
    assert result==outcome
    assert writes==([{'resource_task_finished':True}] if outcome in {'publish_submitted','submitted_unknown'} else [])
