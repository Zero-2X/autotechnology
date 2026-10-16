from adapters.douyin.comment_jobs import worker_error_summary


def test_network_failure_reports_stage_without_the_authenticated_url():
    result=worker_error_summary(RuntimeError('page.goto: net::ERR_CONNECTION_RESET at https://example.com/?secret=private'),'home_navigation')
    assert result['error_code']=='ERR_CONNECTION_RESET'
    assert result['phase']=='home_navigation'
    assert 'secret' not in str(result) and 'example.com' not in str(result)


def test_closed_session_and_profile_conflict_are_distinguished():
    assert worker_error_summary(RuntimeError('Target page, context or browser has been closed'),'comment_scan')['error_code']=='BROWSER_CLOSED'
    assert worker_error_summary(RuntimeError('ProcessSingleton failed'),'browser_launch')['error_code']=='BROWSER_PROFILE_BUSY'
