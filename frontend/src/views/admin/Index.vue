<script setup lang="ts">
import { ref, onMounted } from "vue";
import { ElMessage } from "element-plus";
import * as adminApi from "@/api/admin";
import type {
  AdminOverview,
  AdminUserItem,
  AdminContractItem,
  AdminTemplateItem,
  AdminOrderItem,
} from "@/api/admin";
import { formatDateTime } from "@/utils/date";

// ── State ──
const overview = ref<AdminOverview>({
  total_users: 0, today_new_users: 0, month_reviews: 0, month_revenue: "0",
});
const users = ref<AdminUserItem[]>([]);
const usersTotal = ref(0);
const userSearch = ref("");

const contracts = ref<AdminContractItem[]>([]);
const contractsTotal = ref(0);
const contractSearch = ref("");

const templates = ref<AdminTemplateItem[]>([]);

const orders = ref<AdminOrderItem[]>([]);
const ordersTotal = ref(0);

const activeTab = ref("overview");

// ── API 调用 ──
function handleError(err: unknown, fallback: string) {
  const msg = (err as any)?.response?.data?.message || fallback;
  if ((err as any)?.response?.status !== 403) {
    ElMessage.error(msg);
  }
}

async function fetchOverview() {
  try {
    const { data } = await adminApi.getOverview();
    if (data?.overview) overview.value = data.overview;
  } catch (err) { handleError(err, "加载概览失败"); }
}

async function fetchUsers() {
  try {
    const { data } = await adminApi.listUsers(userSearch.value || undefined);
    users.value = data.items;
    usersTotal.value = data.total;
  } catch (err) { handleError(err, "加载用户列表失败"); }
}

async function toggleUser(userId: string) {
  try {
    await adminApi.toggleUserActive(userId);
    await fetchUsers();
  } catch (err) { handleError(err, "操作失败"); }
}

async function fetchContracts() {
  try {
    const { data } = await adminApi.listContracts(contractSearch.value || undefined);
    contracts.value = data.items;
    contractsTotal.value = data.total;
  } catch (err) { handleError(err, "加载合同列表失败"); }
}

async function fetchTemplates() {
  try {
    const { data } = await adminApi.listTemplates();
    templates.value = Array.isArray(data) ? data : [];
  } catch (err) { handleError(err, "加载模板列表失败"); }
}

async function toggleTemplate(tid: string) {
  try {
    await adminApi.toggleTemplateActive(tid);
    await fetchTemplates();
  } catch (err) { handleError(err, "操作失败"); }
}

async function fetchOrders() {
  try {
    const { data } = await adminApi.listOrders();
    orders.value = data.items;
    ordersTotal.value = data.total;
  } catch (err) { handleError(err, "加载订单列表失败"); }
}

// ── 生命周期 + 懒加载 ──
onMounted(() => { fetchOverview(); });

const loadedTabs = new Set(["overview"]);
function onTabChange(tab: string) {
  if (loadedTabs.has(tab)) return;
  loadedTabs.add(tab);
  if (tab === "users") fetchUsers();
  else if (tab === "contracts") fetchContracts();
  else if (tab === "templates") fetchTemplates();
  else if (tab === "orders") fetchOrders();
}
</script>

<template>
  <div class="page">
    <h2>管理员后台</h2>

    <el-tabs v-model="activeTab" @tab-change="onTabChange">
      <!-- Overview -->
      <el-tab-pane label="概览" name="overview">
        <el-row :gutter="16" style="margin-top:16px">
          <el-col :span="6"><el-card><div class="stat"><span class="num">{{ overview.total_users }}</span><span class="lbl">用户总数</span></div></el-card></el-col>
          <el-col :span="6"><el-card><div class="stat"><span class="num">{{ overview.today_new_users }}</span><span class="lbl">今日新增</span></div></el-card></el-col>
          <el-col :span="6"><el-card><div class="stat"><span class="num">{{ overview.month_reviews }}</span><span class="lbl">本月审核</span></div></el-card></el-col>
          <el-col :span="6"><el-card><div class="stat"><span class="num">¥{{ overview.month_revenue }}</span><span class="lbl">本月收入</span></div></el-card></el-col>
        </el-row>
      </el-tab-pane>

      <!-- Users -->
      <el-tab-pane label="用户管理" name="users">
        <div style="display:flex;gap:12px;margin:16px 0">
          <el-input v-model="userSearch" placeholder="搜索用户名/手机号/昵称" clearable style="width:260px" @clear="fetchUsers" @keyup.enter="fetchUsers" />
          <el-button @click="fetchUsers">搜索</el-button>
        </div>
        <el-table :data="users" stripe>
          <el-table-column prop="username" label="用户名" width="140" />
          <el-table-column prop="phone" label="手机号" width="130" />
          <el-table-column prop="nickname" label="昵称" width="120" />
          <el-table-column prop="role" label="角色" width="80" />
          <el-table-column label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">{{ row.is_active ? '正常' : '禁用' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="注册时间" width="170">
            <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="100">
            <template #default="{ row }">
              <el-button size="small" :type="row.is_active ? 'danger' : 'success'" @click="toggleUser(row.id)">
                {{ row.is_active ? '禁用' : '启用' }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- Templates -->
      <el-tab-pane label="模板管理" name="templates">
        <el-table :data="templates" stripe style="margin-top:16px">
          <el-table-column prop="name" label="模板名称" width="200" />
          <el-table-column prop="category" label="分类" width="100" />
          <el-table-column prop="usage_count" label="使用次数" width="100" />
          <el-table-column label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '停用' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="100">
            <template #default="{ row }">
              <el-button size="small" :type="row.is_active ? 'warning' : 'success'" @click="toggleTemplate(row.id)">
                {{ row.is_active ? '停用' : '启用' }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- Orders -->
      <el-tab-pane label="订单管理" name="orders">
        <el-table :data="orders" stripe style="margin-top:16px">
          <el-table-column prop="order_no" label="订单号" width="220" />
          <el-table-column prop="plan_name" label="套餐" width="100" />
          <el-table-column label="金额" width="80"><template #default="{ row }">¥{{ row.amount }}</template></el-table-column>
          <el-table-column label="状态" width="80">
            <template #default="{ row }"><el-tag :type="row.status === 'paid' ? 'success' : 'info'" size="small">{{ row.status }}</el-tag></template>
          </el-table-column>
          <el-table-column label="创建时间" width="170">
            <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- Contracts -->
      <el-tab-pane label="合同管理" name="contracts">
        <div style="display:flex;gap:12px;margin:16px 0">
          <el-input v-model="contractSearch" placeholder="搜索合同名称" clearable style="width:240px" @clear="fetchContracts" @keyup.enter="fetchContracts" />
          <el-button @click="fetchContracts">搜索</el-button>
        </div>
        <el-table :data="contracts" stripe>
          <el-table-column prop="name" label="合同名称" width="200" />
          <el-table-column prop="type" label="类型" width="100" />
          <el-table-column label="状态" width="100">
            <template #default="{ row }"><el-tag size="small">{{ row.status }}</el-tag></template>
          </el-table-column>
          <el-table-column label="创建时间" width="170">
            <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<style scoped>
.page { max-width: 1200px; margin: 0 auto; padding: 32px; }
.page h2 {
  margin-bottom: 16px;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}
.stat { text-align: center; padding: 12px 0; }
.stat .num { font-size: 32px; font-weight: 700; display: block; color: var(--color-text-primary); }
.stat .lbl { font-size: 13px; color: var(--color-text-secondary); margin-top: 4px; display: block; }

:deep(.el-card) {
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  box-shadow: 0 2px 8px var(--color-shadow);
}
</style>
