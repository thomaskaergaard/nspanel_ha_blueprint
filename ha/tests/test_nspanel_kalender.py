import yaml, json, datetime as dt
from zoneinfo import ZoneInfo
import jinja2
TZ=ZoneInfo('Europe/Copenhagen')
NOW=dt.datetime(2026,11,30,10,0,tzinfo=TZ)
def today_at(t='00:00'): return NOW.replace(hour=0,minute=0,second=0,microsecond=0)
def as_datetime(s):
    d=dt.datetime.fromisoformat(s); return d
def as_local(d): return d.astimezone(TZ) if d.tzinfo else d.replace(tzinfo=dt.timezone.utc).astimezone(TZ)
env=jinja2.Environment(extensions=['jinja2.ext.loopcontrols'])
env.globals.update(today_at=today_at, timedelta=dt.timedelta, as_datetime=as_datetime, namespace=jinja2.utils.Namespace)
env.filters.update(as_local=as_local, to_json=lambda v: json.dumps(v, ensure_ascii=False), int=lambda v,d=0: int(v) if str(v).lstrip('-').isdigit() else d)
env.tests['mapping']=lambda v: isinstance(v,dict)
def native(s):
    try: return json.loads(s)
    except Exception:
        try: return int(s)
        except Exception: return s
pkg=yaml.safe_load(open(__import__('pathlib').Path(__file__).resolve().parents[1] / 'packages' / 'nspanel_kalender.yaml'))
scr=pkg['script']['nspanel_kalender_nspanel_entre']
def run(day, svar, kalendere=None):
    v=dict(scr['variables']); v['day']=day
    if kalendere: v['kalendere']=kalendere
    for k,t in scr['sequence'][0]['variables'].items(): v[k]=native(env.from_string(t).render(**v))
    v['svar']=svar
    for k,t in scr['sequence'][2]['variables'].items(): v[k]=native(env.from_string(t).render(**v).strip())
    return v
if __name__=='__main__':
    K='calendar.affalddk_tornsangervej_7'
    v=run(2,{K:{'events':[{'start':'2026-12-02T07:00:00+01:00','end':'2026-12-02T15:00:00+01:00','summary':'Restaffald'}]}})
    print(v['overskrift'], v['vis'])
    print(run(0,{K:{'events':[]}})['overskrift'], run(0,{K:{'events':[]}})['antal'])
    print(run(1,{})['overskrift'], run(4,{})['overskrift'])
    fam=[{'entity':K,'navn':'Affald','ikon':'trash-can-outline','farve':[96,200,120]},{'entity':'calendar.familie','navn':'Familie','ikon':'account-group','farve':[92,170,255]}]
    ev=[{'start':'2026-12-03','end':'2026-12-04','summary':'Juleferie for børnene'},
        {'start':'2026-12-03T07:00:00+01:00','end':'2026-12-03T15:00:00+01:00','summary':'Restaffald'},
        {'start':'2026-12-02T22:00:00+01:00','end':'2026-12-03T02:00:00+01:00','summary':'Natarbejde'},
        {'start':'2026-12-03T08:15:00+01:00','end':'2026-12-03T09:00:00+01:00','summary':'Tandlæge med Nohr – husk "sygesikringskort" og papirer'},
        {'start':'2026-12-03T12:00:00+01:00','end':'2026-12-03T12:00:00+01:00','summary':'Ring til mor'},
        {'start':'2026-12-03T16:30:00+01:00','end':'2026-12-03T17:30:00+01:00','summary':'Fodbold'},
        {'start':'2026-12-03T18:00:00+01:00','end':'2026-12-03T19:00:00+01:00','summary':'Aftensmad hos farmor og farfar'},
        {'start':'2026-12-03T20:00:00+01:00','end':'2026-12-04T01:00:00+01:00','summary':'Julefrokost'},
        {'start':'2026-12-03T21:00:00+01:00','end':'2026-12-03T22:00:00+01:00','summary':'WWWWWWWWWWWWWWWWWWWWWWWWWW'}]
    v=run(3,{K:{'events':ev[1:2]},'calendar.familie':{'events':ev[:1]+ev[2:]}},fam)
    print(v['overskrift'], v['antal'])
    for r in v['vis']: print(r)
