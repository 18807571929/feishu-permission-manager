#!/usr/bin/env python
# 飞书权限管理系统 - 主调度脚本
# 用法: python main.py       持续运行
#       python main.py --once 单次测试

import sys, json, requests, time, os
from datetime import date, datetime

# ── 读取配置 ──
try:
    from config import FEISHU_APP_ID, FEISHU_APP_SECRET, FEISHU_APP_TOKEN
except ImportError:
    print('错误: 请复制 config.example.py 为 config.py 并填入真实凭证')
    sys.exit(1)

# ── CLI 写操作（user token，绕开 bot 91403）──
CLI = r'F:\GoogleDownload\feishu-cli_v1.35.0_windows-amd64\feishu-cli.exe'

def cli_write(table_id, record_id, fields):
    """用 user token 通过 CLI 更新记录"""
    import subprocess
    env = os.environ.copy()
    env['FEISHU_APP_ID'] = FEISHU_APP_ID
    env['FEISHU_APP_SECRET'] = FEISHU_APP_SECRET
    r = subprocess.run([
        CLI, 'bitable', 'record', 'upsert',
        '--base-token', FEISHU_APP_TOKEN,
        '--table-id', table_id,
        '--as', 'user',
        '--record-id', record_id,
        '--config', json.dumps({'fields': fields})
    ], env=env, capture_output=True, text=True, timeout=15, encoding='utf-8')
    try:
        return json.loads(r.stdout), r.returncode == 0
    except:
        return {}, False

# ── FeishuClient ──
class FeishuClient:
    def __init__(self):
        self.token = None
        self.token_expire = 0

    def _refresh_token(self):
        if self.token and time.time() < self.token_expire - 60:
            return
        r = requests.post('https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal',
            json={'app_id': FEISHU_APP_ID, 'app_secret': FEISHU_APP_SECRET}, timeout=10)
        data = r.json()
        if data.get('code') != 0:
            raise Exception(f'Token获取失败: {data}')
        self.token = data['tenant_access_token']
        self.token_expire = time.time() + data.get('expire', 3600)

    def _headers(self):
        self._refresh_token()
        return {'Authorization': f'Bearer {self.token}', 'Content-Type': 'application/json'}

    def get_records(self, table_id, filter_str=None, page_size=200):
        url = f'https://open.feishu.cn/open-apis/bitable/v1/apps/{FEISHU_APP_TOKEN}/tables/{table_id}/records'
        params = {'page_size': page_size}
        if filter_str:
            params['filter'] = filter_str
        all_records = []
        while True:
            for attempt in range(2):
                try:
                    r = requests.get(url, headers=self._headers(), params=params, timeout=15)
                    break
                except requests.exceptions.Timeout:
                    if attempt == 1: raise
                    time.sleep(2)
            data = r.json()
            if data.get('code') != 0:
                break
            items = (data.get('data') or {}).get('items') or []
            all_records.extend(items)
            if not (data.get('data') or {}).get('has_more'):
                break
            params['page_token'] = (data.get('data') or {}).get('page_token')
        return all_records

    def update_record(self, table_id, record_id, fields):
        url = f'https://open.feishu.cn/open-apis/bitable/v1/apps/{FEISHU_APP_TOKEN}/tables/{table_id}/records/{record_id}'
        r = requests.put(url, headers=self._headers(), json={'fields': fields}, timeout=10)
        return r.json()

# ── 配置 ──
POLL_INTERVAL = 60
OVERDUE_DAYS = 3

# 表ID
TABLE_ROSTER = 'tblyPnm5fqRhOFxH'
TABLE_DEPT = 'tbl0MB7p8XecvNPe'
TABLE_APPROVAL = 'tblQ2pAjwehoX2AQ'
TABLE_BASE = 'tbl1QotTB3TjiIru'

# 权限申请表链接
APPLICATION_URL = 'https://t0rq891jsx0.feishu.cn/base/TyD2bok6cagEassxfUscY4dnnch?table=tblQ2pAjwehoX2AQ&view=vewxaE8GFA'

# 字段ID（更新记录时必需）
FID_PUSHED = 'fldqr6Zr0T'        # 花名册.已推送清单
FID_WRITTEN = 'fldSCB8mst'       # 权限申请表.已写入底表
FID_APPROVER = 'fldwwCHvk5'      # 权限申请表.审批人
FID_APPROVAL_STATUS = 'fld6O2vUqV'  # 权限申请表.审批状态

# ==================== 工具函数 ====================

def send_msg_via_cli(open_id, text):
    """发送消息（bot API）"""
    client = FeishuClient()
    headers = client._headers()
    r = requests.post('https://open.feishu.cn/open-apis/im/v1/messages',
        headers=headers,
        params={'receive_id_type': 'open_id'},
        json={'receive_id': open_id, 'msg_type': 'text',
              'content': json.dumps({'text': text})}, timeout=10)
    return r.json()

def days_since(ms):
    if not ms:
        return None
    try:
        dt = datetime.fromtimestamp(ms / 1000)
        return (date.today() - dt.date()).days
    except:
        return None

def get_all(client, table_id, page_size=200):
    headers = client._headers()
    base = f'https://open.feishu.cn/open-apis/bitable/v1/apps/{FEISHU_APP_TOKEN}'
    url = f'{base}/tables/{table_id}/records'
    params = {'page_size': page_size}
    all_records = []
    while True:
        for attempt in range(2):
            try:
                r = requests.get(url, headers=headers, params=params, timeout=15)
                break
            except requests.exceptions.Timeout:
                if attempt == 1: raise
                time.sleep(2)
        data = r.json()
        if data.get('code') != 0:
            break
        items = (data.get('data') or {}).get('items') or []
        all_records.extend(items)
        if not (data.get('data') or {}).get('has_more'):
            break
        params['page_token'] = data['data']['page_token']
    return all_records

# ==================== 流程一：入职推送 ====================
def process_onboarding(client):
    roster = get_all(client, TABLE_ROSTER)
    unpushed = [rec for rec in roster
                if rec['fields'].get('在职状态') == '在职'
                and not rec['fields'].get('已推送清单')]

    for emp in unpushed:
        f = emp['fields']
        name = f.get('姓名', '??')
        dept = f.get('部门', '??')
        fu = f.get('飞书账号')

        open_id = None
        if fu and isinstance(fu, list) and len(fu) > 0:
            open_id = fu[0].get('id')

        if not open_id:
            continue

        dept_recs = client.get_records(TABLE_DEPT,
            filter_str=f'CurrentValue.[部门名称]="{dept}"')

        seen = set()
        perms = []
        for dr in dept_recs:
            df = dr.get('fields', {})
            pn = df.get('权限名称', '')
            if pn and pn not in seen:
                seen.add(pn)
                perms.append({
                    'name': pn,
                    'type': df.get('账号类型', ''),
                    'need_pwd': df.get('是否需改密', False),
                })

        if not perms:
            continue

        独立 = [p for p in perms if p['type'] == '独立账号']
        共用 = [p for p in perms if p['type'] == '共用账号']
        lines = [f'  . {p["name"]}（独立账号）' for p in 独立]
        for p in 共用:
            tag = ' [离职需改密]' if p['need_pwd'] else ''
            lines.append(f'  . {p["name"]}（共用账号）{tag}')

        text = (f'[新员工入职指引]\n\n'
                f'{name}，欢迎入职 {dept}！\n\n'
                f'可申请权限:\n' + '\n'.join(lines) +
                f'\n\n提交申请: {APPLICATION_URL}')

        if DRY_RUN:
            print(f'  入职推送 [DRY_RUN] {name} {dept} ({len(perms)}项)')
        if not DRY_RUN:
            res = send_msg_via_cli(open_id, text)
            if res.get('code') == 0:
                _, ok = cli_write(TABLE_ROSTER, emp['record_id'], {FID_PUSHED: True})
                tag = 'OK' if ok else '标记失败'
                print(f'  入职推送 [{tag}] {name}')
            else:
                print(f'  入职推送 [发送失败] {name}')

# ==================== 流程三：审批结果通知 ====================
def process_approval(client):
    headers = client._headers()
    apps = get_all(client, TABLE_APPROVAL)

    passed = [rec for rec in apps
              if rec['fields'].get('审批状态') == '通过'
              and not rec['fields'].get('已写入底表')]
    rejected = [rec for rec in apps
                if rec['fields'].get('审批状态') == '驳回'
                and not rec['fields'].get('已写入底表')]

    for rec in passed:
        f = rec['fields']
        name = f.get('申请人', [{}])[0].get('name', '??')
        perms = f.get('申请权限', [])

        owner_tasks = {}
        for pn in perms:
            for dr in client.get_records(TABLE_DEPT,
                    filter_str=f'CurrentValue.[权限名称]="{pn}"'):
                o = dr['fields'].get('开通责任人')
                if o and isinstance(o, list) and len(o) > 0:
                    oid = o[0]['id']
                    if oid not in owner_tasks:
                        owner_tasks[oid] = o[0]['name']
                    break

        for oid, oname in owner_tasks.items():
            msg = (f'[权限开通通知]\n\n'
                   f'{name} 的 {", ".join(perms)} 申请已通过，请开通。\n'
                   f'开通后请在权限底表新增记录确认。')
            if DRY_RUN:
                print(f'  审批通过 [DRY_RUN] {name} -> {oname}')
            else:
                send_msg_via_cli( oid, msg)
                print(f'  审批通过 [OK] {name} -> {oname}')
                _, ok = cli_write(TABLE_APPROVAL, rec['record_id'], {FID_WRITTEN: True})
                if ok:
                   print(f'    -> 已自动标记已写入底表')

    for rec in rejected:
        f = rec['fields']
        name = f.get('申请人', [{}])[0].get('name', '??')
        aid = f.get('申请人', [{}])[0].get('id', '')
        perms = f.get('申请权限', [])
        opinion = f.get('审批意见', '未填写')

        if not aid:
            continue

        msg = (f'[申请被驳回]\n\n'
               f'{name}，你的 {", ".join(perms)} 申请未通过。\n'
               f'审批意见: {opinion}\n\n如需重新申请请提交新申请。')

        if DRY_RUN:
            print(f'  审批驳回 [DRY_RUN] {name}')
        else:
            send_msg_via_cli( aid, msg)
            print(f'  审批驳回 [OK] {name}')
            _, ok = cli_write(TABLE_APPROVAL, rec['record_id'], {FID_WRITTEN: True})
            if ok:
                print(f'    -> 已自动标记已写入底表')

# ==================== 流程四：离职收权 ====================
def process_offboarding(client):
    headers = client._headers()
    roster = get_all(client, TABLE_ROSTER)
    all_base = get_all(client, TABLE_BASE)

    offboarded = [rec for rec in roster
                  if rec['fields'].get('在职状态') == '离职']

    for emp in offboarded:
        ef = emp['fields']
        name = ef.get('姓名', '??')
        dept = ef.get('部门', '??')

        active_perms = []
        for br in all_base:
            bf = br.get('fields', {})
            emp_link = bf.get('员工', [])
            if bf.get('权限状态') != '已开通':
                continue
            if emp_link and emp_link[0].get('text', '') == name:
                closer = bf.get('关闭责任人', [])
                cid = closer[0].get('id', '') if closer else ''
                cname = closer[0].get('name', '') if closer else ''
                active_perms.append({
                    'perm': bf.get('权限名称', ''),
                    'cid': cid,
                    'cname': cname,
                    'need_pwd': bf.get('是否需改密', False),
                })

        if not active_perms:
            continue

        groups = {}
        for ap in active_perms:
            cid = ap['cid']
            if cid not in groups:
                groups[cid] = {'name': ap['cname'], 'close': [], 'pwd': []}
            groups[cid]['close'].append(ap['perm'])
            if ap['need_pwd']:
                groups[cid]['pwd'].append(ap['perm'])

        for cid, info in groups.items():
            close_list = '\n'.join(f'  . {p}' for p in info['close'])
            pwd_section = ''
            if info['pwd']:
                pwd_section = '\n\n[需改密]\n' + '\n'.join(f'  . {p}' for p in info['pwd'])

            msg = (f'[离职权限回收]\n\n'
                   f'{name}（{dept}）已离职。请回收:\n{close_list}'
                   f'{pwd_section}\n\n'
                   f'处理后请将权限底表状态改为"待关闭"。')

            if DRY_RUN:
                print(f'  离职收权 [DRY_RUN] {name} -> {info["name"]}')
            else:
                send_msg_via_cli( cid, msg)
                print(f'  离职收权 [OK] {name} -> {info["name"]}')

# ==================== 流程五：定时催办 ====================
def process_reminder(client):
    headers = client._headers()
    all_base = get_all(client, TABLE_BASE)

    overdue = []
    for rec in all_base:
        f = rec.get('fields', {})
        if f.get('权限状态') != '待关闭':
            continue
        days = days_since(f.get('关闭日期'))
        if days is None or days < OVERDUE_DAYS:
            continue

        closer = f.get('关闭责任人', [])
        cid = closer[0].get('id', '') if closer else ''
        cname = closer[0].get('name', '') if closer else ''
        emp = f.get('员工', [{}])[0].get('text', '??')

        overdue.append({
            'emp': emp, 'perm': f.get('权限名称', ''),
            'cid': cid, 'cname': cname, 'days': days,
        })

    if not overdue:
        return

    groups = {}
    for item in overdue:
        cid = item['cid']
        if cid not in groups:
            groups[cid] = {'name': item['cname'], 'items': []}
        groups[cid]['items'].append(item)

    for cid, info in groups.items():
        lines = '\n'.join(f'  . {it["emp"]} - {it["perm"]}（{it["days"]}天）'
                          for it in info['items'])
        msg = (f'[权限回收催办]\n\n'
               f'以下权限待关闭超过{OVERDUE_DAYS}天:\n{lines}\n\n'
               f'请尽快处理，完成后改状态为"已关闭"。')

        if DRY_RUN:
            print(f'  定时催办 [DRY_RUN] {info["name"]} ({len(info["items"])}项)')
        else:
            send_msg_via_cli( cid, msg)
            print(f'  定时催办 [OK] {info["name"]} ({len(info["items"])}项)')

# ==================== 审批人自动填充 ====================
def process_autofill(client):
    """扫描待审申请，自动填入审批人（从部门权限清单取开通责任人）"""
    apps = client.get_records(TABLE_APPROVAL,
        filter_str='CurrentValue.[审批状态]="待审"')

    for rec in apps:
        f = rec.get('fields', {})
        # 已有审批人的跳过
        if f.get('审批人'):
            continue

        # 获取部门名：优先从关联员工查花名册
        dept_name = ''
        linked = f.get('关联员工', [])
        if linked and isinstance(linked, list) and len(linked) > 0:
            emp_name = linked[0].get('text', '') if isinstance(linked[0], dict) else ''
            if emp_name:
                for rr in client.get_records(TABLE_ROSTER):
                    if rr.get('fields', {}).get('姓名') == emp_name:
                        dept_name = rr['fields'].get('部门', '')
                        break

        if not dept_name:
            continue

        # 从部门权限清单查开通责任人
        dept_recs = client.get_records(TABLE_DEPT,
            filter_str=f'CurrentValue.[部门名称]="{dept_name}"')

        owner_ids = []
        for dr in dept_recs:
            owners = dr.get('fields', {}).get('开通责任人', [])
            if owners and isinstance(owners, list) and len(owners) > 0:
                for o in owners:
                    if isinstance(o, dict) and o.get('id'):
                        owner_ids.append({'id': o['id']})
                break

        if not owner_ids:
            continue

        name = f.get('申请人', [{}])[0].get('name', '??')
        perms = f.get('申请权限', [])
        perm_text = ', '.join(perms) if perms else '权限申请'

        if DRY_RUN:
            print(f'  审批人填充 [DRY_RUN] {name} {dept_name}')
        else:
            _, ok = cli_write(TABLE_APPROVAL, rec['record_id'], {FID_APPROVER: owner_ids})
            tag = 'OK' if ok else 'FAIL'
            print(f'  审批人填充 [{tag}] {name}')

            # 通知审批人：有人申请权限
            if ok and owner_ids:
                msg = (f'[新的权限申请]\n\n'
                       f'{name} 申请了以下权限:\n  {perm_text}\n\n'
                       f'请在权限申请表中审批。')
                for o in owner_ids:
                    res = send_msg_via_cli(o['id'], msg)
                    if res.get('code') == 0:
                        print(f'    -> 已通知审批人')

# ==================== 主循环 ====================
def main():
    client = FeishuClient()
    print(f'===== 权限管理主调度启动 =====')
    print(f'DRY_RUN={DRY_RUN}  轮询间隔={POLL_INTERVAL}s')
    print(f'流程: 入职推送 | 审批通知 | 离职收权 | 定时催办')

    while True:
        try:
            print(f'\n--- {datetime.now().strftime("%H:%M:%S")} ---')
            process_autofill(client)
            process_onboarding(client)
            process_approval(client)
            process_offboarding(client)
            process_reminder(client)
        except Exception as e:
            print(f'[ERROR] {e}')

        time.sleep(POLL_INTERVAL)

if __name__ == '__main__':
    import sys
    DRY_RUN = '--dry' in sys.argv
    ONCE = '--once' in sys.argv

    client = FeishuClient()
    mode = '测试模式' if DRY_RUN else '正式模式'
    print(f'===== 飞书权限管理 ({mode}) =====')

    if ONCE:
        process_autofill(client)
        process_onboarding(client)
        process_approval(client)
        process_offboarding(client)
        process_reminder(client)
        print('===== 单次完成 =====')
    else:
        main()
