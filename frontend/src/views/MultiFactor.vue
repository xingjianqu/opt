
<template>
  <div class="page-wrap">
    <!-- ============ 查询模块 ============ -->
    <el-card class="query-card" shadow="never">
      <template #header>
        <div class="card-title">测试数据查询 · 多因子</div>
      </template>

      <el-form label-width="88px" class="query-form">
        <el-row :gutter="16">
          <!-- 类型 -->
          <el-col :span="6">
            <el-form-item label="类型" required>
              <el-select v-model="q.type_choice" placeholder="选择类型" style="width:100%">
                <el-option label="BY 机台" value="机台"/>
                <el-option label="BY 工单" value="工单"/>
                <el-option label="BY 通道" value="通道"/>
                <el-option label="BY 日期" value="日期"/>
                <el-option label="BY 人员" value="人员"/>
                <el-option label="BY wafer" value="wafer"/>
                <el-option label="BY Fiber" value="Fiber"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 厂区 -->
          <el-col :span="6">
            <el-form-item label="厂区">
              <el-select v-model="q.sites" multiple collapse-tags collapse-tags-tooltip placeholder="选择厂区" style="width:100%">
                <el-option v-for="s in SITE_OPTIONS" :key="s.value" :label="s.label" :value="s.value"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 物料号 -->
          <el-col :span="6">
            <el-form-item label="物料号" :error="materialError">
              <el-select v-model="q.part_no"
                         filterable remote clearable reserve-keyword
                         placeholder="输入关键词搜索（260/262/280开头）"
                         :remote-method="remoteSearchPartNo"
                         :loading="partNoLoading" style="width:100%">
                <el-option v-for="p in partNoOpts" :key="p" :label="p" :value="p"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 是否过滤异常值 -->
          <el-col :span="6">
            <el-form-item label="异常过滤">
              <el-select v-model="q.filter_outliers" style="width:100%">
                <el-option :value="false" label="否"/>
                <el-option :value="true"  label="是"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 起止日期 -->
          <el-col :span="6">
            <el-form-item label="开始日期" required>
              <el-date-picker v-model="q.start_date" type="date" placeholder="起始时间不超过1个月" :disabled-date="disableAfterEnd" style="width:100%"/>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="结束日期" required>
              <el-date-picker v-model="q.end_date" type="date" placeholder="起始时间不超过1个月" :disabled-date="disableBeforeStart" style="width:100%"/>
            </el-form-item>
          </el-col>

          <!-- 工单（按物料+时间联动） -->
          <el-col :span="5">
            <el-form-item label="工单" :required="q.type_choice==='工单'">
              <el-select v-model="q.workorders" multiple collapse-tags collapse-tags-tooltip placeholder="按物料+时间自动联动" style="width:100%">
                <el-option v-for="w in workorderOpts" :key="w" :label="w" :value="w"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 机台（按物料+时间+工单联动） -->
          <el-col :span="5">
            <el-form-item label="机台" :required="q.type_choice==='机台'">
              <el-select v-model="q.machines" multiple collapse-tags collapse-tags-tooltip :disabled="!readyForMachines" placeholder="按物料+时间+工单自动联动" style="width:100%">
                <el-option v-for="m in machineOpts" :key="m" :label="m" :value="m"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 通道 -->
          <el-col :span="4">
            <el-form-item label="通道" :required="q.type_choice==='通道'">
              <el-select v-model="q.channels" multiple collapse-tags collapse-tags-tooltip placeholder="选择通道" style="width:100%">
                <el-option v-for="c in CH_OPTIONS" :key="c" :label="c" :value="c"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- Wafer 类型 -->
          <el-col :span="4">
            <el-form-item label="Wafer类型" :required="q.type_choice==='wafer'">
              <el-select v-model="q.wafer_types" multiple collapse-tags collapse-tags-tooltip placeholder="选择Wafer类型" style="width:100%">
                <el-option v-for="w in WAFER_TYPE_OPTIONS" :key="w.value" :label="w.label" :value="w.value"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 人员（联动） -->
          <el-col v-if="q.type_choice==='人员'" :span="5">
            <el-form-item label="人员" required>
              <el-select v-model="q.operators" multiple collapse-tags collapse-tags-tooltip placeholder="按物料+时间自动联动" style="width:100%">
                <el-option v-for="op in operatorOpts" :key="op" :label="op" :value="op"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 温度 -->
          <el-col :span="5">
            <el-form-item label="温度">
              <el-select v-model="q.temps" multiple collapse-tags collapse-tags-tooltip placeholder="选择温度" style="width:100%">
                <el-option v-for="t in TEMP_OPTIONS" :key="t.value" :label="t.label" :value="t.value"/>
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider/>

        <!-- ============ 因子数量 & 因子组（工站 + 参数类型） ============ -->
        <el-row :gutter="16" class="mt-2">
          <el-col :span="6">
            <el-form-item label="因子数量" required>
              <el-select v-model="q.factor_count" style="width:100%">
                <el-option v-for="n in [2,3,4,5]" :key="n" :label="n" :value="n"/>
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 因子行：不使用 Card，按图片并排呈现 -->
        <el-row v-for="(f, idx) in q.factors" :key="idx" :gutter="16" class="factor-row">
          <el-col :span="6">
            <el-form-item :label="`工站 ${idx+1}`" required label-width="100px" class="nowrap-label">
              <el-select v-model="f.station" placeholder="选择工站" style="width:100%" @change="() => onFactorStationChange(idx)">
                <el-option v-for="s in stationOpts" :key="s" :label="s" :value="s"/>
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item :label="`参数类型 ${idx+1}`" required label-width="100px" class="nowrap-label">
              <el-select v-model="f.parameter_type" placeholder="参数类型" style="width:100%">
                <el-option v-for="p in paramOptsList[idx]" :key="p" :label="p" :value="p"/>
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <div class="mt-2">
          <el-button type="primary" @click="onSearch" :loading="loading">查询</el-button>
          <el-button @click="onReset">重置</el-button>
          <el-button @click="exportExcel" :disabled="!tableData.length">导出表格</el-button>
        </div>
      </el-form>
    </el-card>

    <!-- ============ 结果模块 ============ -->
    <div class="grid-2" v-if="chartOption">
      <!-- 左：图表卡 -->
      <el-card class="result-card" shadow="never">
        <template #header>
          <div class="card-title">箱型图</div>
        </template>
        <v-chart :option="chartOption" autoresize class="chart-echarts"/>
      </el-card>

          </div>

    <!-- 下：明细表 -->
    <el-card class="table-card" shadow="never">
      <template #header>
        <div class="card-title">明细数据</div>
      </template>

      <el-table :data="pagedData" border size="small" style="width:100%" v-loading="loading">
        <el-table-column prop="row_no" label="序号" width="70" fixed="left"/>
        <el-table-column prop="PART_NO" label="物料号" width="110"/>
        <el-table-column prop="SN" label="SN" width="160"/>
        <el-table-column prop="WorkOrder" label="工单号" width="120"/>
        <el-table-column prop="Station" label="工站" width="120"/>
        <el-table-column prop="Operator" label="人员" width="90"/>
        <!-- WAFER 类型列（与单因子保持一致） -->
        <el-table-column prop="TIA" label="TIA" width="80"/>
        <el-table-column prop="PIC" label="PIC" width="80"/>
        <el-table-column prop="Laser" label="Laser" width="80"/>
        <el-table-column prop="PD" label="PD" width="80"/>
        <el-table-column prop="PCBA" label="PCBA" width="80"/>
        <el-table-column prop="DSP" label="DSP" width="80"/>
        <el-table-column prop="Temp" label="温度" width="80"/>
        <el-table-column prop="CH" label="通道" width="80"/>
        <!-- ★ 多参数：把参数行转列（值为 ItemVal），列头使用 “站点::参数” 可读名 -->
        <el-table-column v-for="col in paramColumns" :key="col" :prop="col" :label="col" width="140"/>
        <!-- 保留原始参数值（可选隐藏） -->
        <el-table-column prop="ItemName" label="参数类型(原)" width="140"/>
        <el-table-column prop="ItemVal" label="测试值(原)" width="120"/>
        <el-table-column :prop="endTimeKey" label="测试时间" width="180"/>
      </el-table>

      <div class="table-pager">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next, jumper"
          :total="tableData.length"
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="pageSizes"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed, nextTick } from 'vue'
import axios from 'axios'
import * as XLSX from 'xlsx'
import { ElMessage } from 'element-plus'

import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CustomChart, BoxplotChart, ScatterChart, LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, TitleComponent, DataZoomComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

use([CustomChart,BoxplotChart, LineChart, ScatterChart, GridComponent, TooltipComponent, LegendComponent, TitleComponent, DataZoomComponent, CanvasRenderer])

// ===================== 常量 & 查询态 =====================
const SITE_OPTIONS = [
  { label:'苏州', value:'苏州' }, { label:'泰国', value:'泰国' },
  { label:'铜陵', value:'铜陵' }, { label:'台湾', value:'台湾' },
]
const CH_OPTIONS = Array.from({ length: 16 }, (_, i) => i + 1)
const WAFER_TYPE_OPTIONS = [
  { label: 'TIA', value: 'TIA' },
  { label: 'PIC', value: 'PIC' },
  { label: 'Laser', value: 'Laser' },
  { label: 'PD', value: 'PD' },
  { label: 'PCBA', value: 'PCBA' },
  { label: 'DSP', value: 'DSP' },
]
const TEMP_OPTIONS = [
  { label: '低', value: '0.000' }, { label: '中', value: '25.000' }, { label: '高', value: '55.000' }
]

const q = ref({
  type_choice: '人员',
  sites: SITE_OPTIONS.map(s => s.value),
  part_no: '',
  filter_outliers: false,
  start_date: '',
  end_date: '',
  workorders: [] as string[],
  machines: [] as string[],
  channels: [] as number[],
  wafer_types: [] as string[],
  operators: [] as string[],
  temps: TEMP_OPTIONS.map(t => t.value),
  // 多因子
  factor_count: 2,
  factors: Array.from({ length: 2 }, () => ({ station: '', parameter_type: '' })) as Array<{ station: string; parameter_type: string }>,
})

// 选项集
const stationOpts = ref<string[]>([])
const workorderOpts = ref<string[]>([])
const machineOpts = ref<string[]>([])
const operatorOpts = ref<string[]>([])
// 参数类型：为每个因子单独维护一个候选列表
const paramOptsList = ref<string[][]>([[], []])

// 表格 & 图表
const loading = ref(false)
const chartOption = ref<any | null>(null)
const tableData = ref<any[]>([])

// 分页
const currentPage = ref(1)
const pageSize = ref(20)
const pageSizes = [10, 20, 50, 100]
const pagedData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return tableData.value.slice(start, start + pageSize.value)
})
function handleSizeChange() { currentPage.value = 1 }
function handleCurrentChange() {}

// 导出列（动态）
const endTimeKey = computed(() => (tableData.value[0] && ('End_Time' in tableData.value[0])) ? 'End_Time' : 'EndTime')
const paramColumns = computed(() => {
  if (!tableData.value.length) return []
  const known = new Set(['row_no','PART_NO','SN','WorkOrder','Station','Operator','TIA','PIC','Laser','PD','PCBA','DSP','Temp','CH','ItemName','ItemVal','EndTime','End_Time','WAFER'])
  return Object.keys(tableData.value[0]).filter(k => k.includes('::') && !known.has(k))
})

// ===================== 工具函数 =====================
const materialError = ref('')
function validPartNo(v: string) {
  if (!v) { materialError.value = ''; return true }
  const ok = /^(260|262|280).*/.test(v)
  materialError.value = ok ? '' : '只能以 260/262/280 开头'
  return ok
}
function hasValidPartNoStrict(v: string) { return !!v && /^(260|262|280)/.test(v) }
function daysDiff(a: any, b: any) { return Math.ceil((new Date(b).getTime() - new Date(a).getTime()) / 86400000) }
function disableAfterEnd(d: Date) { if (!q.value.end_date) return false; return d > new Date(q.value.end_date) }
function disableBeforeStart(d: Date) { if (!q.value.start_date) return false; return d < new Date(q.value.start_date) }
function fmt(d: any) { if (!d) return ''; const dt = new Date(d); const m = (dt.getMonth()+1+'').padStart(2,'0'); const dd = (dt.getDate()+'' ).padStart(2,'0'); return `${dt.getFullYear()}-${m}-${dd}` }
// 用 custom 系列绘制盒：传入 data=[xFloat, [min,q1,med,q3,max]]
function renderItemBox(params: any, api: any) {
  const xFloat = Number(api.value(0))
  const raw = api.value(1)

  // —— 关键：不是五数数组就跳过，避免“NaN is not iterable” ——
  if (!Array.isArray(raw) || raw.length < 5) return
  const arr = raw.map((v: any) => Number(v))
  // 有任何非有限数也跳过（与 ECharts boxplot 的“缺数据不画”一致）
  if (!arr.every(Number.isFinite)) return
  const [min, q1, med, q3, max] = arr

  // 坐标到像素
  const pQ1 = api.coord([xFloat, q1])
  const pQ3 = api.coord([xFloat, q3])
  const pMin = api.coord([xFloat, min])
  const pMax = api.coord([xFloat, max])
  const yMed = api.coord([xFloat, med])[1]

  // 盒宽，至少 2px，避免为 0 时不可见
  const w = Math.max(2, api.size([0.24, 0])[0])
  const xL = pQ1[0] - w / 2
  const xR = pQ1[0] + w / 2
  const color = (api as any).visual?.('color') || '#5470c6'

  return {
    type: 'group',
    children: [
      { type: 'line', shape: { x1: (xL + xR) / 2, y1: pMin[1], x2: (xL + xR) / 2, y2: pQ1[1] }, style: { stroke: color, lineWidth: 1 } },
      { type: 'line', shape: { x1: (xL + xR) / 2, y1: pQ3[1], x2: (xL + xR) / 2, y2: pMax[1] }, style: { stroke: color, lineWidth: 1 } },
      { type: 'rect', shape: { x: xL, y: pQ3[1], width: w, height: pQ1[1] - pQ3[1] }, style: { stroke: color, fill: '#fff', lineWidth: 2 } },
      { type: 'line', shape: { x1: xL, y1: yMed, x2: xR, y2: yMed }, style: { stroke: color, lineWidth: 2 } },
    ],
  }
}


// 抖动偏移：在已有“温度 seriesIdx + xIndex + ptIdx”的基础上叠加“因子位移”
// 让温度散点与对应“因子箱体”并排对齐：
// 根据因子序号计算分组中心位移（px），再叠加少量可复现抖动
// 分组位移（与箱体簇对齐）：把每个因子沿着“类目宽度=1”的坐标轴做±偏移
// === 因子偏移（px）+ 抖动（px） ===
// 保持与箱体的宽度一致（对应 boxplot 的 boxWidth: [20, 36]）

function fracOffset(fi: number, count: number, span = 0.32) {
  if (count <= 1) return 0
  return (fi - (count - 1) / 2) * span
}
function fracJitter(xi: number, fi: number, count: number, ptIdx: number, amp = 0.06) {
  const seed = Math.sin((xi + 1) * 12.9898 + (ptIdx + 1) * 78.233 + (fi + 1) * 37.719) * 43758.5453
  const frac = seed - Math.floor(seed)
  return (frac - 0.5) * amp
}
// 主因子工站（用于人员联动的站点上下文，取第一个已选站点）
const primaryStation = computed(() => (q.value.factors.find(f => !!f.station)?.station) || '')

// ===================== 远程/联动 =====================
let partNoTimer: number | null = null
const partNoOpts = ref<string[]>([])
const partNoLoading = ref(false)
async function remoteSearchPartNo(query: string) {
  if (partNoTimer) window.clearTimeout(partNoTimer)
  partNoTimer = window.setTimeout(async () => {
    if (!query) { partNoOpts.value = []; return }
    partNoLoading.value = true
    try {
      const { data } = await axios.post('/analysis/type1/meta/partnos', { part_no: query, sites: q.value.sites })
      partNoOpts.value = Array.isArray(data) ? data : []
    } finally { partNoLoading.value = false }
  }, 300) as unknown as number
}

async function fetchWorkorders() {
  const { data } = await axios.post('/analysis/type1/meta/workorders', { part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites })
  workorderOpts.value = data || []
}
async function fetchStations() {
  // 清空所有因子的站点/参数
  q.value.factors.forEach(f => { f.station = ''; f.parameter_type = '' })
  paramOptsList.value = q.value.factors.map(() => [])
  q.value.operators = []; operatorOpts.value = []
  const { data } = await axios.post('/analysis/type1/meta/stations', { part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites })
  stationOpts.value = data || []
}
async function fetchMachines() {
  const { data } = await axios.post('/analysis/type1/meta/machines', { part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), workorders: q.value.workorders, sites: q.value.sites })
  machineOpts.value = data || []
}
async function fetchOperators() {
  const { data } = await axios.post('/analysis/type1/meta/operators', { part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites })
  operatorOpts.value = Array.isArray(data) ? data : []
  q.value.operators = (q.value.operators || []).filter(op => operatorOpts.value.includes(op))
}
async function fetchParamsForFactor(idx: number) {
  const st = q.value.factors[idx]?.station
  if (!st) { paramOptsList.value[idx] = []; q.value.factors[idx].parameter_type = ''; return }
  const { data } = await axios.post('/analysis/type1/meta/params-by-station', { station: st, part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites })
  paramOptsList.value[idx] = data || []
  if (!paramOptsList.value[idx].includes(q.value.factors[idx].parameter_type)) q.value.factors[idx].parameter_type = ''
}
function onFactorStationChange(idx: number) { fetchParamsForFactor(idx) }

// 是否满足可以加载机台
const readyForMachines = computed(() => {
  const hasPart = hasValidPartNoStrict(q.value.part_no)
  const hasTime = !!q.value.start_date && !!q.value.end_date
  const hasWO = Array.isArray(q.value.workorders) ? q.value.workorders.length > 0 : !!q.value.workorders
  return hasPart && hasTime && hasWO
})

// —— 监听：物料失效 → 清空关联选择 ——
watch(() => q.value.part_no, (v) => {
  if (!hasValidPartNoStrict(v)) {
    q.value.factors.forEach(f => { f.station = ''; f.parameter_type = '' })
    stationOpts.value = []; paramOptsList.value = q.value.factors.map(() => [])
    q.value.operators = []; operatorOpts.value = []
  }
})

// —— 监听：物料/时间/厂区变化 → 刷新 工单/工站 ——
watch([() => q.value.part_no, () => q.value.start_date, () => q.value.end_date, () => q.value.sites], async () => {
  if (!hasValidPartNoStrict(q.value.part_no) || !q.value.start_date || !q.value.end_date) return
  await Promise.all([fetchWorkorders(), fetchStations()])
})

// —— 监听：可加载机台 → 拉机台 ——
watch([readyForMachines, () => q.value.sites], async ([ok]) => { if (ok) await fetchMachines() })

// —— 监听：获取人员（严格 gating） ——
watch([
  () => q.value.part_no,
  () => q.value.start_date,
  () => q.value.end_date,
  () => q.value.type_choice,
  () => q.value.sites,
], async () => {
  q.value.operators = []; operatorOpts.value = []
  if (!hasValidPartNoStrict(q.value.part_no) || !q.value.start_date || !q.value.end_date || !q.value.type_choice ) return
  if (q.value.type_choice !== '人员') return
  await fetchOperators()
})

// —— 监听：因子数量变化 → 重置/扩容数组 ——
watch(() => q.value.factor_count, async (n) => {
  const k = Number(n)
  const old = q.value.factors.slice()
  q.value.factors = Array.from({ length: k }, (_, i) => old[i] || { station: '', parameter_type: '' })
  paramOptsList.value = Array.from({ length: k }, (_, i) => paramOptsList.value[i] || [])
  // 若缩短，清理多余
  await nextTick()
})

// —— 监听：每个因子的工站变化 → 拉参数列表 ——
watch(() => q.value.factors.map(f => f.station), (arr) => {
  arr.forEach((_, idx) => fetchParamsForFactor(idx))
})

// ===================== 查询/渲染 =====================
async function onSearch() {
  // 基本校验
  if (!q.value.start_date || !q.value.end_date || !hasValidPartNoStrict(q.value.part_no)) {
    ElMessage.warning('请完整填写时间，物料号需以 260/262/280 开头'); return
  }
  if (daysDiff(q.value.start_date, q.value.end_date) > 31) { ElMessage.warning('时间范围不得超过 31 天'); return }
  if (![2,3,4,5].includes(Number(q.value.factor_count))) { ElMessage.warning('因子数量仅支持 2–5'); return }
  const missing = q.value.factors.findIndex(f => !f.station || !f.parameter_type)
  if (missing >= 0) { ElMessage.warning(`请完善因子 ${missing + 1} 的工站与参数类型`); return }
  // 类型专属校验
  if (q.value.type_choice === '工单' && (!q.value.workorders?.length)) { ElMessage.warning('类型为 BY 工单 时必须选择工单'); return }
  if (q.value.type_choice === '机台' && (!q.value.machines?.length)) { ElMessage.warning('类型为 BY 机台 时必须选择机台'); return }
  if (q.value.type_choice === '通道' && (!q.value.channels?.length)) { ElMessage.warning('类型为 BY 通道 时必须选择通道'); return }
  if (q.value.type_choice === 'wafer' && (!q.value.wafer_types?.length)) { ElMessage.warning('BY wafer 时请至少选择 1 个 Wafer 类型'); return }
  if (q.value.type_choice === '人员' && (!q.value.operators?.length)) { ElMessage.warning('类型为 BY 人员 时必须选择人员'); return }

  const payload: any = {
    type_choice: q.value.type_choice,
    start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date),
    part_no: q.value.part_no,
    filter_outliers: q.value.filter_outliers,
    sites: q.value.sites,
    workorders: q.value.workorders,
    machines: q.value.machines,
    channels: q.value.channels,
    wafer_types: q.value.wafer_types,
    operators: q.value.operators,
    temps: q.value.temps,
    factor_count: q.value.factor_count,
    factors: q.value.factors,
  }

  loading.value = true
  try {
    // 新接口：多因子箱线图 + 多因子明细
    const [boxResp, tableResp] = await Promise.all([
      axios.post('/analysis/type2/multiboxplot-data', payload),
      axios.post('/analysis/type2/multi-table', payload),
    ])

    const mbp = boxResp.data as {
      x_field: string
      categories: string[]
      params: string[]
      series: Array<{ station: string; parameter_type: string; box: number[][]; mean: number[]; points_by_temp: Record<string, Array<[number, number]>> }>
    }

    if (!mbp || !Array.isArray(mbp.categories) || (mbp.series?.length || 0) === 0) {
      chartOption.value = null
      tableData.value = Array.isArray(tableResp.data) ? tableResp.data : []
      ElMessage.info('筛选条件下没有图表数据，请检查筛选条件')
      return
    }

    // —— 组装 ECharts ——
    const hasTemp = (mbp.series?.[0]?.points_by_temp && Object.keys(mbp.series[0].points_by_temp).length > 0)
    const factorCount = mbp.series.length

    // 图例：显示“均值”与温度（箱体不在图例中，避免拥挤）
    const tempKeys = Array.from(new Set(mbp.series.flatMap(s => Object.keys(s.points_by_temp || {}))))

    // series 列表：按因子追加 boxplot + mean line + (per factor, per temp) scatter
    const seriesArr: any[] = []
    mbp.series.forEach((s, fi) => {
      const name = `${s.station}::${s.parameter_type}`
      const xOff = fracOffset(fi, factorCount)

      // 1) 箱体：使用 custom + value 轴（与散点/均值共享坐标系）
      const boxData = (s.box || []).map((stats: any, xi: number) => {
      const arr = Array.isArray(stats) ? stats : [NaN, NaN, NaN, NaN, NaN]
      return [xi + xOff, arr]
})
      seriesArr.push({
        name,                  // 不必进图例
        type: 'custom',
        xAxisIndex: 1,         // ← 关键：与散点/均值用同一根 value 轴
        renderItem: renderItemBox,
        data: boxData,
        z: 2,
        tooltip: {
          valueFormatter: (v: any) => v,
          formatter: (p: any) => {
            const [min, q1, med, q3, max] = p.value[1]
            const cat = mbp.categories[Math.round(p.value[0] - xOff)] ?? ''
            return [
              `${name}`,
              `${cat}`,
              `min: ${min}`,
              `q1 : ${q1}`,
              `med: ${med}`,
              `q3 : ${q3}`,
              `max: ${max}`
            ].join('<br/>')
          }
        }
      })

      // 2) 均值虚线 + 点（沿用上一版，已 xAxisIndex:1 并做 xOff）
      seriesArr.push({
        name: '均值',
        type: 'line',
        xAxisIndex: 1,
        data: (s.mean || []).map((v: number, xi: number) => [xi + xOff, v]),
        connectNulls: true,
        smooth: 0,
        symbol: 'circle', symbolSize: 6,
        z: 5,
        lineStyle: { type: 'dashed', width: 2 },
      })

      // 3) 温度散点（与箱体同轴；x= xi + xOff + jitter）
      Object.entries(s.points_by_temp || {}).forEach(([t, pts]: any) => {
        const data = (pts || []).map((p: number[], ptIdx: number) => {
          const xi = p[0], y = p[1]
          return [xi + xOff + fracJitter(xi, fi, factorCount, ptIdx), y]
        })
        seriesArr.push({
          name: `T=${t}`,
          type: 'scatter',
          xAxisIndex: 1,
          data,
          symbolSize: 5,
          z: 1,
        })
      })
    })


    chartOption.value = {
      title: { text: `多因子箱型图（按 ${mbp.x_field} 聚合）`, left: 'center', top: 6, textStyle: { fontSize: 14 } },
      legend: { top: 6, right: 12, data: ['均值', ...(hasTemp ? tempKeys.map(t => `T=${t}`) : [])], icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { fontSize: 12 } },
      grid: { left: 52, right: 64, top: 56, bottom: 110 },
      tooltip: { trigger: 'item' },
      xAxis: [
        { type: 'category', data: mbp.categories, boundaryGap: true, axisLabel: { rotate: 0, margin: 14 } },
        { type: 'value',
          min: -0.5,
          max: mbp.categories.length - 0.5,
          show: false,  // 全隐藏
          axisTick: { show: false }, axisLine: { show: false }, splitLine: { show: false }
        },
      ],
      yAxis: { type: 'value', name: '' },
      dataZoom: [
        { type: 'slider', height: 22, bottom: 8 },
        { type: 'inside' },
        { type: 'slider', yAxisIndex: 0, orient: 'vertical', right: 6, top: 64, bottom: 86, width: 16, filterMode: 'none' },
      ],
      series: seriesArr,
    }

    // 表格
    tableData.value = Array.isArray(tableResp.data) ? tableResp.data : []
    ElMessage.success(`查询到 ${tableData.value.length} 条记录`)
  } finally { loading.value = false }
}

function onReset() {
  q.value = {
    type_choice: '人员',
    sites: SITE_OPTIONS.map(s => s.value),
    part_no: '',
    filter_outliers: false,
    start_date: '',
    end_date: '',
    workorders: [], machines: [], channels: [], wafer_types: [], operators: [],
    temps: TEMP_OPTIONS.map(t => t.value),
    factor_count: 2,
    factors: Array.from({ length: 2 }, () => ({ station: '', parameter_type: '' })),
  }
  chartOption.value = null
  stationOpts.value = []; workorderOpts.value = []; machineOpts.value = []; operatorOpts.value = []
  paramOptsList.value = [[], []]
  tableData.value = []
}

function exportExcel() {
  if (!tableData.value?.length) { ElMessage.warning('没有数据可导出'); return }
  const wb = XLSX.utils.book_new()
  const ws = XLSX.utils.json_to_sheet(tableData.value)
  XLSX.utils.book_append_sheet(wb, ws, '多因子明细')
  XLSX.writeFile(wb, `multi_factors_${Date.now()}.xlsx`)
}

</script>

<style scoped>
.page-wrap { padding: 14px; }
.card-title { font-weight: 600; font-size: 14px; }
.query-card { margin-bottom: 12px; }
.result-card { margin-right: 0; }
.grid-2 { display: grid; grid-template-columns: 1fr; gap: 12px; align-items: stretch; }
.table-card { margin-top: 12px; }
.table-pager { display: flex; justify-content: flex-end; margin-top: 8px; }
.chart-echarts { width: 100%; height: 420px; }
/* 因子行样式 */
.factor-row { margin-bottom: 8px; }
.factor-title { font-weight: 600; }
.right-stats { min-height: 420px; display: flex; }
.rs-body { flex: 1; display: grid; gap: 8px; align-content: start; }
.rs-row { display: flex; justify-content: space-between; padding: 6px 10px; border-bottom: 1px dashed #e5e7eb; }

/* 美化 */
.el-card{ border-radius: 10px; border: 1px solid #e9ecef; box-shadow: 0 6px 18px rgba(0,0,0,0.06); }
.el-card__header{ background: #fff; border-bottom-color: #eff2f5; font-weight: 600; }
.nowrap-label .el-form-item__label{ white-space: nowrap; }
</style>
