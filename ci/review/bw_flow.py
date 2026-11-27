"""App Review flow for Brickline Web (iOS Simulator), driven through Appium/XCUITest accessibility labels.
Every step takes a screenshot into out/; a failed step dumps the page source and is recorded, the flow carries on so one run shows all problems."""
import os, sys, time, traceback
from appium import webdriver
from appium.options.ios import XCUITestOptions
from appium.webdriver.common.appiumby import AppiumBy

import signal
import subprocess
class Watchdog(BaseException): pass
def _wd(*a): raise Watchdog()
signal.signal(signal.SIGALRM, _wd)
OUT = 'out'; os.makedirs(OUT, exist_ok=True)
CODE = os.environ.get('BW_REVIEW_CODE', '')
EMAIL = os.environ.get('BW_REVIEW_EMAIL', '')
opts = XCUITestOptions()
opts.udid = os.environ['UDID']
opts.bundle_id = 'com.bricklineweb.app'
opts.new_command_timeout = 600
opts.set_capability('wdaLaunchTimeout', 600000)
opts.set_capability('usePrebuiltWDA', True)
opts.set_capability('derivedDataPath', os.environ['RUNNER_TEMP'] + '/wda')
opts.set_capability('wdaStartupRetries', 2)
opts.set_capability('showXcodeLog', False)
opts.set_capability('forceSimulatorSoftwareKeyboardPresence', True)
opts.set_capability('shouldTerminateApp', True)
opts.set_capability('autoAcceptAlerts', False)
d = webdriver.Remote('http://127.0.0.1:4723', options=opts)
fails = []; n = 0
try: d.update_settings({'waitForIdleTimeout': 0, 'animationCoolOffTimeout': 0, 'snapshotMaxDepth': 60})
except Exception as e: print('settings', e)
REC = subprocess.Popen(['xcrun', 'simctl', 'io', os.environ['UDID'], 'recordVideo', '--codec', 'h264', '--force', OUT + '/review.mp4'])
time.sleep(4)
d.terminate_app('com.bricklineweb.app'); time.sleep(2)
d.activate_app('com.bricklineweb.app')   # the recording starts with the app launch
signal.alarm(3300)

def shot(tag):
    global n; n += 1
    d.get_screenshot_as_file('%s/%02d_%s.png' % (OUT, n, tag))

def dump(tag):
    try: open('%s/src_%s.xml' % (OUT, tag), 'w').write(d.page_source)
    except Exception as e: print('dump failed', e)

def q(s): return s.replace("'", "\\'")

def find(text, exact=True, types=None, timeout=6):
    end = time.time() + timeout
    while time.time() < end:
        for pred in (["label == '%s' OR name == '%s'" % (q(text), q(text))] if exact else []) + ["label CONTAINS[c] '%s' OR name CONTAINS[c] '%s'" % (q(text), q(text))]:
            if types: pred = '(' + pred + ') AND (' + ' OR '.join("type == 'XCUIElementType%s'" % t for t in types) + ')'
            try:
                els = [e for e in d.find_elements(AppiumBy.IOS_PREDICATE, pred) if e.is_displayed()]
            except Exception: els = []
            if els: return els[-1] if text in ('Menu', 'Services', 'Home', 'Music', 'Assistant') else els[0]
        time.sleep(0.7)
    return None

def step(tag, fn):
    print('STEP', tag, flush=True)
    try:
        fn(); time.sleep(1.5); shot(tag)
    except Exception as e:
        fails.append(tag); print('FAILED', tag, repr(e)[:300]); traceback.print_exc(limit=2)
        try: shot('FAIL_' + tag); dump(tag)
        except Exception: pass

def find_any(text, exact=True, types=None):
    pred = "label == '%s' OR name == '%s'" % (q(text), q(text)) if exact else "label CONTAINS[c] '%s'" % q(text)
    if types: pred = '(' + pred + ') AND (' + ' OR '.join("type == 'XCUIElementType%s'" % t for t in types) + ')'
    try: return d.find_elements(AppiumBy.IOS_PREDICATE, pred)
    except Exception: return []

def tap(text, exact=True, types=None, timeout=6):
    e = find(text, exact, types, timeout)
    h = d.get_window_size()['height']
    for _ in range(12):
        if e: break
        anys = [x for x in find_any(text, exact, types) if x.location['x'] >= 0 and x.location['y'] < 20000]
        if anys:
            y = anys[0].location['y']
            (swipe_down if y < 130 else swipe_up)(0.35); time.sleep(0.6)
        else:
            swipe_up(0.35); time.sleep(0.6)
        e = find(text, exact, types, 2)
    if not e: raise RuntimeError('not found: ' + text)
    e.click()

def swipe_up(frac=0.55, dur=0.12):
    w = d.get_window_size()
    d.execute_script('mobile: dragFromToForDuration', {'duration': dur, 'fromX': w['width'] / 2, 'fromY': w['height'] * 0.72, 'toX': w['width'] / 2, 'toY': w['height'] * (0.72 - frac)})

def swipe_down(frac=0.55, dur=0.12):
    w = d.get_window_size()
    d.execute_script('mobile: dragFromToForDuration', {'duration': dur, 'fromX': w['width'] / 2, 'fromY': w['height'] * 0.3, 'toX': w['width'] / 2, 'toY': w['height'] * (0.3 + frac)})

def type_into(kind, text):
    e = d.find_elements(AppiumBy.IOS_PREDICATE, "type == 'XCUIElementType%s' AND visible == 1" % kind)
    if not e: raise RuntimeError('no ' + kind)
    e[0].click(); time.sleep(0.6); e[0].send_keys(text)


import atexit
def stop_rec():
    if REC.poll() is not None: return
    try:
        REC.send_signal(signal.SIGINT); REC.wait(timeout=120); print('recording stopped rc', REC.returncode)
    except Exception as e:
        print('stop_rec failed', e); REC.kill()

atexit.register(stop_rec)
TABT = ['Link', 'Button', 'Other', 'StaticText']

def reset_ui():
    """close chat dialog / keyboard if they are open"""
    e = find('Close chat', exact=True, types=['Button'], timeout=1)
    if e: e.click(); time.sleep(1)
    e = find('Done', exact=True, types=['Button'], timeout=1)
    if e: e.click(); time.sleep(0.5)

def tab(name):
    def f():
        reset_ui(); tap(name, types=TABT); time.sleep(2)
    return f

time.sleep(7); shot('launch')
def to_footer():
    for _ in range(14):
        if find('Website by', exact=False, timeout=1): break
        swipe_up(0.6); time.sleep(0.4)
step('services_tab', tab('Services'))

def assistant():
    tap('Assistant', types=['Button', 'Link', 'Other']); time.sleep(3); shot('assistant_open')
    e = None
    for _ in range(10):
        els = d.find_elements(AppiumBy.CLASS_NAME, 'XCUIElementTypeTextView') or d.find_elements(AppiumBy.CLASS_NAME, 'XCUIElementTypeTextField')
        if els: e = els[0]; break
        time.sleep(1)
    if not e: dump('assistant_nofield'); raise RuntimeError('no chat field')
    e.click(); time.sleep(1); e.send_keys('How much is a one-page website?'); time.sleep(1); shot('assistant_typed')
    b = find('Send', types=['Button'], timeout=4)
    if b: b.click()
    time.sleep(12)
step('assistant', assistant)
step('assistant_close', lambda: [reset_ui(), time.sleep(1)])
step('home_tab', tab('Home'))
step('menu_open', tab('Menu'))

def language(cur, name):
    def f():
        sel = None
        for attempt in range(8):
            for pred in ("(label CONTAINS '%s' OR name CONTAINS '%s' OR value CONTAINS '%s') AND type != 'XCUIElementTypeStaticText' AND type != 'XCUIElementTypeLink'" % (cur, cur, cur),
                         "label CONTAINS '%s' OR name CONTAINS '%s' OR value CONTAINS '%s'" % (cur, cur, cur)):
                els = [x for x in d.find_elements(AppiumBy.IOS_PREDICATE, pred) if x.is_displayed()]
                if els: sel = els[-1]; break
            if sel: break
            swipe_up(0.35); time.sleep(0.6)
        if not sel: dump('lang_' + name); raise RuntimeError('language select not found')
        sel.click(); time.sleep(2); shot('lang_popup_' + name)
        opt = find(name, exact=True, types=['Button', 'StaticText', 'Other', 'MenuItem', 'Cell'], timeout=6)
        if not opt: dump('lang_nopopup_' + name); raise RuntimeError('language option not found: ' + name)
        opt.click(); time.sleep(5)
    return f
step('open_sign_in', lambda: tap('Sign in', types=['Link', 'Button']))
step('sign_in_page', lambda: time.sleep(2))
step('email_code_link', lambda: tap('Use an email code instead', types=['Button', 'Link', 'StaticText', 'Other']))
def field(kind_list, text, tag):
    for i in range(9):
        els = []
        for k in kind_list: els += [x for x in d.find_elements(AppiumBy.CLASS_NAME, 'XCUIElementType' + k) if x.is_displayed()]
        if els: break
        if i >= 1: swipe_up(0.35)
        time.sleep(1)
    if not els: dump(tag); raise RuntimeError('no field ' + tag)
    els[0].click(); time.sleep(1); els[0].send_keys(text); time.sleep(1)
step('type_email', lambda: field(['TextField'], EMAIL, 'email'))
step('email_me_code', lambda: [tap('Email me a code', types=['Button', 'Link', 'Other'])])
step('type_code', lambda: field(['TextField'], CODE, 'code'))
def submit_code():
    e = find('Sign in', types=['Button'], timeout=4)
    if e: e.click()
step('submit_code', submit_code)
def signed():
    if not find('Signed in as', exact=False, timeout=20): dump('notsigned'); raise RuntimeError('not signed in')
step('signed_in', signed)
step('signed_in_scroll', lambda: swipe_up(0.5))
step('services_after', tab('Services'))
step('menu_signed_in', tab('Menu'))
step('my_projects', lambda: tap('My projects', types=['Link', 'Button']))
def delete_acct():
    for _ in range(6):
        if find('Delete account', timeout=1): break
        swipe_up(0.6); time.sleep(0.5)
    tap('Delete account', types=['Button', 'Link', 'StaticText', 'Other'])
step('delete_account', delete_acct)
def dismiss():
    time.sleep(1.5); shot('delete_dialog'); d.switch_to.alert.dismiss()
step('delete_cancel', dismiss)
step('footer_badge', to_footer)
step('end', lambda: time.sleep(2))
print('FAILED STEPS:', fails)
stop_rec()
try: d.quit()
except Exception: pass
sys.exit(1 if any(f in fails for f in ('open_sign_in', 'email_code_link', 'type_email', 'email_me_code', 'type_code', 'signed_in')) else 0)
