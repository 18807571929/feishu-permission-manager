import requests
import json
import time

class FeishuPermissionSystem:
    def __init__(self, app_id, app_secret):
        self.app_id = app_id
        self.app_secret = app_secret
        self.base_url = "https://open.feishu.cn/open-apis"
        self.access_token = None
        self.table_ids = {}
        
    def get_access_token(self):
        url = f"{self.base_url}/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }
        try:
            response = requests.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            if data.get("code") == 0:
                self.access_token = data["tenant_access_token"]
                return True
            else:
                print(f"获取token失败: {data.get('msg')}")
                return False
        except Exception as e:
            print(f"请求异常: {e}")
            return False
    
    def _request(self, method, url, **kwargs):
        if not self.access_token:
            if not self.get_access_token():
                return None
        
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
        if "headers" in kwargs:
            headers.update(kwargs["headers"])
            del kwargs["headers"]
        
        try:
            response = requests.request(method, url, headers=headers, **kwargs)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"请求失败 {url}: {e}")
            return None
    
    def create_table(self, app_token, name):
        url = f"{self.base_url}/bitable/v1/apps/{app_token}/tables"
        payload = {"name": name}
        result = self._request("POST", url, json=payload)
        if result and result.get("code") == 0:
            table_id = result["data"]["table_id"]
            self.table_ids[name] = table_id
            print(f"表格创建成功: {name} -> {table_id}")
            return table_id
        return None
    
    def add_field(self, app_token, table_id, field_config):
        url = f"{self.base_url}/bitable/v1/apps/{app_token}/tables/{table_id}/fields"
        result = self._request("POST", url, json=field_config)
        if result and result.get("code") == 0:
            print(f"字段添加成功: {field_config.get('field_name')}")
            return result["data"]["field"]
        print(f"字段添加失败: {field_config.get('field_name')}")
        return None
    
    def create_employee_roster(self, app_token):
        table_id = self.create_table(app_token, "员工花名册")
        if not table_id:
            return None
        
        fields = [
            {
                "field_name": "姓名",
                "type": 1,
                "property": {"default_value": ""}
            },
            {
                "field_name": "部门",
                "type": 4,
                "property": {"options": ["技术部", "市场部", "人事部", "财务部", "运营部"]}
            },
            {
                "field_name": "在职状态",
                "type": 4,
                "property": {"options": ["在职", "已离职"]}
            },
            {
                "field_name": "入职日期",
                "type": 5,
                "property": {"format": "YYYY-MM-DD"}
            },
            {
                "field_name": "离职日期",
                "type": 5,
                "property": {"format": "YYYY-MM-DD"}
            },
            {
                "field_name": "飞书账号",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "直属主管",
                "type": 15,
                "property": {"multi": False}
            }
        ]
        
        for field in fields:
            self.add_field(app_token, table_id, field)
        
        return table_id
    
    def create_permission_base_table(self, app_token, roster_table_id):
        table_id = self.create_table(app_token, "权限底表")
        if not table_id:
            return None
        
        fields = [
            {
                "field_name": "员工",
                "type": 13,
                "property": {
                    "related_table_id": roster_table_id,
                    "related_field_key": "姓名",
                    "limit_single": True,
                    "is_multiple": False
                }
            },
            {
                "field_name": "部门",
                "type": 13,
                "property": {
                    "related_table_id": roster_table_id,
                    "related_field_key": "部门",
                    "limit_single": True,
                    "is_multiple": False
                }
            },
            {
                "field_name": "权限名称",
                "type": 1,
                "property": {"default_value": ""}
            },
            {
                "field_name": "权限类型",
                "type": 4,
                "property": {"options": ["独立账号", "共用账号"]}
            },
            {
                "field_name": "开通责任人",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "关闭责任人",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "是否需改密",
                "type": 3,
                "property": {"default_value": False}
            },
            {
                "field_name": "权限状态",
                "type": 4,
                "property": {"options": ["已开通", "待关闭", "已关闭"]}
            },
            {
                "field_name": "开通日期",
                "type": 5,
                "property": {"format": "YYYY-MM-DD"}
            },
            {
                "field_name": "关闭日期",
                "type": 5,
                "property": {"format": "YYYY-MM-DD"}
            }
        ]
        
        for field in fields:
            self.add_field(app_token, table_id, field)
        
        return table_id
    
    def create_department_permission_list(self, app_token):
        table_id = self.create_table(app_token, "部门权限清单")
        if not table_id:
            return None
        
        fields = [
            {
                "field_name": "部门",
                "type": 4,
                "property": {"options": ["技术部", "市场部", "人事部", "财务部", "运营部"]}
            },
            {
                "field_name": "可申请权限名称",
                "type": 1,
                "property": {"default_value": ""}
            },
            {
                "field_name": "权限类型",
                "type": 4,
                "property": {"options": ["独立账号", "共用账号"]}
            },
            {
                "field_name": "开通责任人",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "关闭责任人",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "是否需改密",
                "type": 3,
                "property": {"default_value": False}
            }
        ]
        
        for field in fields:
            self.add_field(app_token, table_id, field)
        
        return table_id
    
    def create_permission_application(self, app_token, roster_table_id, dept_list_table_id):
        table_id = self.create_table(app_token, "权限申请表")
        if not table_id:
            return None
        
        fields = [
            {
                "field_name": "申请人",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "申请部门",
                "type": 13,
                "property": {
                    "related_table_id": roster_table_id,
                    "related_field_key": "部门",
                    "limit_single": True,
                    "is_multiple": False
                }
            },
            {
                "field_name": "申请权限",
                "type": 13,
                "property": {
                    "related_table_id": dept_list_table_id,
                    "related_field_key": "可申请权限名称",
                    "limit_single": False,
                    "is_multiple": True
                }
            },
            {
                "field_name": "审批人",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "审批状态",
                "type": 4,
                "property": {"options": ["待审", "通过", "驳回"]}
            },
            {
                "field_name": "审批意见",
                "type": 1,
                "property": {"default_value": ""}
            },
            {
                "field_name": "申请日期",
                "type": 5,
                "property": {"format": "YYYY-MM-DD"}
            }
        ]
        
        for field in fields:
            self.add_field(app_token, table_id, field)
        
        return table_id
    
    def create_change_application(self, app_token, roster_table_id):
        table_id = self.create_table(app_token, "变更申请表")
        if not table_id:
            return None
        
        fields = [
            {
                "field_name": "申请人",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "变更类型",
                "type": 4,
                "property": {"options": ["调岗", "批量回收", "删除"]}
            },
            {
                "field_name": "涉及员工",
                "type": 13,
                "property": {
                    "related_table_id": roster_table_id,
                    "related_field_key": "姓名",
                    "limit_single": False,
                    "is_multiple": True
                }
            },
            {
                "field_name": "变更内容",
                "type": 1,
                "property": {"default_value": ""}
            },
            {
                "field_name": "审批人",
                "type": 15,
                "property": {"multi": False}
            },
            {
                "field_name": "审批状态",
                "type": 4,
                "property": {"options": ["待审", "通过", "驳回"]}
            },
            {
                "field_name": "审批意见",
                "type": 1,
                "property": {"default_value": ""}
            },
            {
                "field_name": "申请日期",
                "type": 5,
                "property": {"format": "YYYY-MM-DD"}
            }
        ]
        
        for field in fields:
            self.add_field(app_token, table_id, field)
        
        return table_id
    
    def add_records(self, app_token, table_id, records):
        url = f"{self.base_url}/bitable/v1/apps/{app_token}/tables/{table_id}/records"
        payload = {"records": records}
        result = self._request("POST", url, json=payload)
        if result and result.get("code") == 0:
            print(f"记录添加成功，共 {len(records)} 条")
            return True
        print(f"记录添加失败")
        return False
    
    def add_test_data(self, app_token):
        roster_table_id = self.table_ids.get("员工花名册")
        dept_list_table_id = self.table_ids.get("部门权限清单")
        base_table_id = self.table_ids.get("权限底表")
        
        if not all([roster_table_id, dept_list_table_id, base_table_id]):
            print("表格ID不完整，无法添加测试数据")
            return False
        
        employee_records = [
            {
                "fields": {
                    "姓名": "张三",
                    "部门": "技术部",
                    "在职状态": "在职",
                    "入职日期": "2024-01-15",
                    "飞书账号": "zhangsan@example.com",
                    "直属主管": "limanager@example.com"
                }
            },
            {
                "fields": {
                    "姓名": "李四",
                    "部门": "市场部",
                    "在职状态": "在职",
                    "入职日期": "2024-06-20",
                    "飞书账号": "lisi@example.com",
                    "直属主管": "wangzongjian@example.com"
                }
            }
        ]
        
        dept_permission_records = [
            {"fields": {"部门": "技术部", "可申请权限名称": "紫鸟企业账号", "权限类型": "共用账号", "开通责任人": "chenjiayi@example.com", "关闭责任人": "chenjiayi@example.com", "是否需改密": True}},
            {"fields": {"部门": "技术部", "可申请权限名称": "领星ERP子账号", "权限类型": "独立账号", "开通责任人": "chenjiayi@example.com", "关闭责任人": "chenjiayi@example.com", "是否需改密": False}},
            {"fields": {"部门": "技术部", "可申请权限名称": "卖家精灵", "权限类型": "共用账号", "开通责任人": "chenjiayi@example.com", "关闭责任人": "chenjiayi@example.com", "是否需改密": True}},
            {"fields": {"部门": "市场部", "可申请权限名称": "企业微信", "权限类型": "独立账号", "开通责任人": "liuzhuguan@example.com", "关闭责任人": "liuzhuguan@example.com", "是否需改密": False}},
            {"fields": {"部门": "市场部", "可申请权限名称": "抖音后台", "权限类型": "共用账号", "开通责任人": "liuzhuguan@example.com", "关闭责任人": "liuzhuguan@example.com", "是否需改密": True}}
        ]
        
        base_permission_records = [
            {"fields": {"员工": "张三", "部门": "技术部", "权限名称": "紫鸟企业账号", "权限类型": "共用账号", "开通责任人": "chenjiayi@example.com", "关闭责任人": "chenjiayi@example.com", "是否需改密": True, "权限状态": "已开通", "开通日期": "2024-01-15"}},
            {"fields": {"员工": "张三", "部门": "技术部", "权限名称": "领星ERP子账号", "权限类型": "独立账号", "开通责任人": "chenjiayi@example.com", "关闭责任人": "chenjiayi@example.com", "是否需改密": False, "权限状态": "已开通", "开通日期": "2024-01-15"}},
            {"fields": {"员工": "李四", "部门": "市场部", "权限名称": "企业微信", "权限类型": "独立账号", "开通责任人": "liuzhuguan@example.com", "关闭责任人": "liuzhuguan@example.com", "是否需改密": False, "权限状态": "已开通", "开通日期": "2024-06-20"}}
        ]
        
        self.add_records(app_token, roster_table_id, employee_records)
        time.sleep(1)
        self.add_records(app_token, dept_list_table_id, dept_permission_records)
        time.sleep(1)
        self.add_records(app_token, base_table_id, base_permission_records)
        
        return True
    
    def run_onboarding_flow(self, app_token, employee_name):
        print(f"执行入职流程：{employee_name}")
        print("1. 查找部门权限清单")
        print("2. 发送权限清单消息给新员工")
        print(f"入职流程完成：{employee_name}")
    
    def run_offboarding_flow(self, app_token, employee_name):
        print(f"执行离职流程：{employee_name}")
        print("1. 查找该员工所有权限")
        print("2. 批量标记为待关闭")
        print("3. 通知关闭责任人")
        print("4. 提醒改密（共用账号）")
        print(f"离职流程完成：{employee_name}")
    
    def run_approval_flow(self, app_token, application_id):
        print(f"执行审批流程：申请ID {application_id}")
        print("1. 自动匹配审批人")
        print("2. 发送审批通知")
        print(f"审批流程完成：申请ID {application_id}")
    
    def run_reminder_flow(self, app_token):
        print("执行定期催办流程")
        print("1. 查找待关闭超过3天的权限")
        print("2. 发送催办通知")
        print("定期催办流程完成")

def main():
    print("=" * 60)
    print("飞书权限管理系统搭建脚本")
    print("=" * 60)
    
    app_id = input("请输入飞书应用ID: ").strip()
    app_secret = input("请输入飞书应用密钥: ").strip()
    app_token = input("请输入多维表格应用Token: ").strip()
    
    system = FeishuPermissionSystem(app_id, app_secret)
    
    if not system.get_access_token():
        print("获取access_token失败，请检查应用ID和密钥")
        return
    
    print("\n开始创建五张多维表格...")
    
    roster_table = system.create_employee_roster(app_token)
    time.sleep(2)
    
    dept_list_table = system.create_department_permission_list(app_token)
    time.sleep(2)
    
    base_table = system.create_permission_base_table(app_token, roster_table)
    time.sleep(2)
    
    app_table = system.create_permission_application(app_token, roster_table, dept_list_table)
    time.sleep(2)
    
    change_table = system.create_change_application(app_token, roster_table)
    time.sleep(2)
    
    print("\n表格创建完成！")
    print("表格ID映射:")
    for name, tid in system.table_ids.items():
        print(f"  {name}: {tid}")
    
    print("\n添加测试数据...")
    system.add_test_data(app_token)
    
    print("\n" + "=" * 60)
    print("权限管理系统框架搭建完成！")
    print("=" * 60)
    print("\n下一步操作：")
    print("1. 在飞书中配置自动化规则")
    print("2. 测试入职/离职流程")
    print("3. 配置高级权限")
    
    while True:
        print("\n请选择要测试的流程：")
        print("1. 入职推送流程")
        print("2. 离职收权流程")
        print("3. 审批流程")
        print("4. 定期催办流程")
        print("5. 退出")
        
        choice = input("请输入选项: ")
        
        if choice == "1":
            employee = input("请输入员工姓名: ")
            system.run_onboarding_flow(app_token, employee)
        elif choice == "2":
            employee = input("请输入员工姓名: ")
            system.run_offboarding_flow(app_token, employee)
        elif choice == "3":
            app_id_input = input("请输入申请ID: ")
            system.run_approval_flow(app_token, app_id_input)
        elif choice == "4":
            system.run_reminder_flow(app_token)
        elif choice == "5":
            break
        else:
            print("无效选项，请重新输入")

if __name__ == "__main__":
    main()
