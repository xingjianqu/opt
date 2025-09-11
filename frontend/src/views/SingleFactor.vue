<template>
  <div class="page-wrap">
    <!-- ============ 查询模块 ============ -->
    <el-card class="query-card" shadow="never">
      <template #header>
        <div class="card-title">测试数据查询</div>
      </template>

      <el-form label-width="88px" class="query-form">
        <el-row :gutter="16">
          <el-col :span="6">
            <el-form-item label="类型" required>
              <el-select v-model="q.type_choice" placeholder="选择类型" style="width:100%">
                <el-option label="BY 机台"  value="机台" />
                <el-option label="BY 工单"  value="工单" />
                <el-option label="BY 通道"  value="通道" />
                <el-option label="BY 日期"  value="日期" />
                <el-option label="BY 人员"  value="人员" />
                <el-option label="BY wafer" value="wafer" />
                <el-option label="BY Fiber" value="Fiber" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="厂区">
              <el-select v-model="q.sites" multiple collapse-tags collapse-tags-tooltip placeholder="选择厂区" style="width:100%">
                <el-option v-for="s in SITE_OPTIONS" :key="s.value" :label="s.label" :value="s.value" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="物料号" :error="materialError" required>
              <el-input v-model.trim="q.part_no" placeholder="选择物料号（260/262/280开头）" />
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item :label-width="130" required>
              <template #label>
                <span class="nowrap">是否过滤异常值</span>
              </template>
                   <el-select v-model="q.filter_outliers" style="width:100%">
                   <el-option label="否" :value="false"/>
                   <el-option label="是" :value="true"/>
                 </el-select>
            </el-form-item>
          </el-col>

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

          <el-col :span="6">
            <el-form-item label="通道" :required="q.type_choice==='通道'">
              <el-select v-model="q.channels" multiple placeholder="请选择" style="width:100%">
                <el-option v-for="c in CH_OPTIONS" :key="c" :label="String(c)" :value="c"/>
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="参数类型" required>
              <el-select v-model="q.parameter_type" placeholder="选择参数类型" style="width:100%">
                <el-option v-for="p in paramOpts" :key="p" :label="p" :value="p" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="4">
            <el-form-item label="工站"required>
              <el-select v-model="q.station" placeholder="选择工站" @change="fetchParams" style="width:100%">
                <el-option v-for="s in stationOpts" :key="s" :label="s" :value="s"/>
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="5">
            <el-form-item label="工单" :required="q.type_choice==='工单'">
              <el-select v-model="q.workorders" multiple :multiple-limit="10" collapse-tags collapse-tags-tooltip placeholder="按物料+时间自动联动" style="width:100%">
                <el-option v-for="w in workorderOpts" :key="w" :label="w" :value="w"/>
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="4" >
            <el-form-item label="Wafer类型">
              <el-select v-model="q.wafer_types" multiple collapse-tags collapse-tags-tooltip
                         placeholder="选择Wafer类型" style="width:100%">
                <el-option v-for="w in WAFER_TYPE_OPTIONS" :key="w.value" :label="w.label" :value="w.value"/>
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="5">
            <el-form-item label="温度">
              <el-select v-model="q.temps" multiple collapse-tags collapse-tags-tooltip placeholder="多选温度" style="width:100%">
                <el-option v-for="t in TEMP_OPTIONS" :key="t.value" :label="t.label" :value="t.value"/>
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="5">
            <el-form-item label="测试机台" :required="q.type_choice==='机台'">
              <el-select v-model="q.machines" multiple :multiple-limit="10" collapse-tags collapse-tags-tooltip placeholder="按物料/时间/工单联动" style="width:100%">
                <el-option v-for="m in machineOpts" :key="m" :label="m" :value="m"/>
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 右下角操作按钮 -->
        <div class="query-actions">
          <el-button @click="onReset">重置</el-button>
          <el-button @click="exportExcel">导出</el-button>
          <el-button type="primary" @click="onSearch">查询</el-button>
        </div>
      </el-form>
    </el-card>

    <!-- ============ 结果模块：图表 ============ -->
<!--    <el-card class="result-card" shadow="never">-->
<!--      <template #header>-->
<!--        <div class="card-title">图表分析</div>-->
<!--      </template>-->
<!--      <div class="chart-wrap" v-loading="loading">-->
<!--        <img v-if="imgUrl" :src="imgUrl" class="chart-img" alt="boxplot"/>-->
<!--        <el-empty v-else description="暂无图表" />-->
<!--      </div>-->
<!--    </el-card>-->

    <el-card class="result-card" shadow="never">
      <template #header>
        <div class="card-title">图表分析</div>
      </template>

            <!-- 左图右表 -->
      <div class="grid-2" v-if="chartOption">
        <!-- 左：图表卡 -->
        <el-card class="result-card" shadow="never">
          <template #header>
            <div class="card-title">箱型图</div>
          </template>
          <v-chart :option="chartOption" autoresize class="chart-echarts" />
        </el-card>

        <!-- 右：管控参数卡（独立卡片） -->
        <el-card class="stats-card" shadow="never">
          <template #header>
            <div class="card-title">管控参数</div>
          </template>
          <div class="right-stats">
            <div class="rs-body">
              <div class="rs-row"><span>管控上限</span><b>{{ fmtNum(rightStats.usl) }}</b></div>
              <div class="rs-row"><span>管控下限</span><b>{{ fmtNum(rightStats.lsl) }}</b></div>
              <div class="rs-row"><span>均值</span><b>{{ fmtNum(rightStats.mean) }}</b></div>
              <div class="rs-row"><span>标准差</span><b>{{ fmtNum(rightStats.std) }}</b></div>
              <div class="rs-row"><span>CPK</span><b>{{ fmtNum(rightStats.cpk) }}</b></div>
              <div class="rs-row"><span>散点数量</span><b>{{ rightStats.count }}</b></div>
            </div>
          </div>
        </el-card>
      </div>

      <!-- 下方每类统计（与横坐标一一对应） -->
      <el-card class="table-like-card" v-if="bottomStats.length" shadow="never">
        <template #header>
          <div class="card-title">分类统计</div>
        </template>
        <div class="bottom-stats">
          <div class="bs-row head">
            <div>类别</div><div>均值</div><div>标准差</div><div>CPK</div><div>散点数</div>
          </div>
          <div class="bs-body">
            <div class="bs-row" v-for="s in bottomStats" :key="s.category">
              <div class="cat">{{ s.category }}</div>
              <div>{{ fmtNum(s.mean) }}</div>
              <div>{{ fmtNum(s.std) }}</div>
              <div>{{ fmtNum(s.cpk) }}</div>
              <div>{{ s.count }}</div>
            </div>
          </div>
        </div>
      </el-card>
    </el-card>

    <!-- ============ 结果模块：数据表 ============ -->
    <el-card class="table-card" shadow="never">
      <template #header>
        <div class="card-title">明细数据</div>
      </template>
      <el-table :data="pagedData" border size="small" style="width:100%" v-loading="loading">
        <el-table-column prop="row_no"    label="序号" width="70" fixed="left"/>
        <el-table-column prop="PART_NO"   label="物料号" width="100"/>
        <el-table-column prop="SN"        label="SN" width="160"/>
        <el-table-column prop="WorkOrder" label="工单号" width="120"/>
        <el-table-column prop="Station"   label="工站" width="120"/>
        <el-table-column prop="Operator"  label="人员" width="80"/>
        <el-table-column prop="TIA"       label="TIA"   width="80"/>
        <el-table-column prop="PIC"       label="PIC"   width="80"/>
        <el-table-column prop="Laser"     label="Laser" width="80"/>
        <el-table-column prop="PD"        label="PD"    width="80"/>
        <el-table-column prop="PCBA"      label="PCBA"  width="80"/>
        <el-table-column prop="DSP"       label="DSP"   width="80"/>
        <el-table-column prop="Temp"      label="温度" width="80"/>
        <el-table-column prop="CH"        label="通道" width="80"/>
        <el-table-column prop="ItemName"  label="参数类型" width="140"/>
        <el-table-column prop="ItemVal"   label="测试值" width="120"/>
        <el-table-column prop="EndTime"  label="测试时间" width="180"/>
      </el-table>

      <!-- 分页条（放在表格正下方） -->
      <div class="table-pagination">
        <el-pagination
          background
          layout="sizes, prev, pager, next, jumper, total"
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

<!--      <el-table :data="tableData" border size="small" style="width:100%" v-loading="loading">-->
<!--        <el-table-column prop="row_no"    label="序号" width="70" fixed="left"/>-->
<!--        <el-table-column prop="PART_NO"   label="物料号" width="100"/>-->
<!--        <el-table-column prop="SN"        label="SN" width="160"/>-->
<!--        <el-table-column prop="WorkOrder" label="工单号" width="120"/>-->
<!--        <el-table-column prop="Station"   label="工站" width="120"/>-->
<!--        <el-table-column prop="Operator"  label="人员" width="80"/>-->
<!--        <el-table-column prop="TIA"       label="TIA"   width="80"/>-->
<!--        <el-table-column prop="PIC"       label="PIC"   width="80"/>-->
<!--        <el-table-column prop="Laser"     label="Laser" width="80"/>-->
<!--        <el-table-column prop="PD"        label="PD"    width="80"/>-->
<!--        <el-table-column prop="PCBA"      label="PCBA"  width="80"/>-->
<!--        <el-table-column prop="DSP"       label="DSP"   width="80"/>-->
<!--        <el-table-column prop="Temp"      label="温度" width="80"/>-->
<!--        <el-table-column prop="CH"        label="通道" width="80"/>-->
<!--        <el-table-column prop="ItemName"  label="参数类型" width="140"/>-->
<!--        <el-table-column prop="ItemVal"   label="测试值" width="120"/>-->
<!--        <el-table-column prop="EndTime"  label="测试时间" width="180"/>-->
<!--      </el-table>-->
<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import axios from 'axios'
import * as XLSX from 'xlsx'
import { ElMessage } from 'element-plus'

import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { BoxplotChart, ScatterChart } from 'echarts/charts'
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  TitleComponent,
  DataZoomComponent,   // ← 新增
  MarkLineComponent    // ← 新增
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

// 注册到 ECharts
use([
  BoxplotChart,
  ScatterChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  TitleComponent,
  DataZoomComponent,   // ← 新增
  MarkLineComponent,   // ← 新增
  CanvasRenderer
])
const chartOption = ref<any | null>(null)
const rightStats  = ref<{usl?:number|null; lsl?:number|null; mean?:number|null; std?:number|null; cpk?:number|null; count:number}>({count:0})
const bottomStats = ref<Array<{category:string; mean:number; std:number; cpk:number; count:number}>>([])

const SITE_OPTIONS = [
  { label:'苏州', value:'苏州' }, { label:'泰国', value:'泰国' },
  { label:'铜陵', value:'铜陵' }, { label:'台湾', value:'台湾' },
]
const CH_OPTIONS = Array.from({ length: 16 }, (_, i) => i + 1)
const WAFER_TYPE_OPTIONS = [
  { label: 'TIA', value: 'TIA' },
  { label: 'PIC', value: 'PIC' },
  { label: 'Laser', value: 'Laser' },
  { label: 'PD',  value: 'PD' },
  { label: 'PCBA', value: 'PCBA' },
  { label: 'DSP',  value: 'DSP' },
]
const TEMP_OPTIONS = [
  {label:'低', value:'0.000'}, {label:'中', value:'25.000'}, {label:'高', value:'55.000'}
]
const q = ref({
  type_choice: '人员',
  sites: SITE_OPTIONS.map(s => s.value),
  part_no: '',
  filter_outliers: false,
  station: '',
  parameter_type: '',
  start_date: '',
  end_date: '',
  workorders: [] as string[],
  machines: [] as string[],
  channels: [] as number[],
  wafer_types: [] as string[],
  temps: TEMP_OPTIONS.map(t => t.value),
})

const stationOpts   = ref<string[]>([])
const paramOpts     = ref<string[]>([])
const workorderOpts = ref<string[]>([])
const machineOpts   = ref<string[]>([])
const tableData     = ref<any[]>([])
const materialError = ref('')
const loading       = ref(false)

// —— 分页状态 ——
const pageSizes = [20, 50, 100, 200]
const pageSize = ref(50)        // 默认每页 50 条
const currentPage = ref(1)

// —— 当前页数据（前端分页）——
const pagedData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return tableData.value.slice(start, start + pageSize.value)
})

// 数据或页大小变化时校正页码，避免越界
watch([tableData, pageSize], () => {
  const total = tableData.value.length
  const maxPage = Math.max(1, Math.ceil((total || 1) / pageSize.value))
  if (currentPage.value > maxPage) currentPage.value = 1
})

// 事件处理
function handleSizeChange(size: number) {
  pageSize.value = size
  currentPage.value = 1
}
function handleCurrentChange(page: number) {
  currentPage.value = page
}

/* 工具 */
function fmt(d: string | number | Date | null): string {
  if (!d) return ''
  const t = new Date(d)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())} 00:00:00`
}
function daysDiff(a: any, b: any) {
  return Math.abs((+new Date(a) - +new Date(b)) / 86400000)
}
function disableAfterEnd(d: Date) {
  if (!q.value.end_date) return false
  return d > new Date(q.value.end_date)
}
function disableBeforeStart(d: Date) {
  if (!q.value.start_date) return false
  return d < new Date(q.value.start_date)
}
function validPartNo(v: string) {
  if (!v) { materialError.value = ''; return true }
  const ok = /^(260|262|280).*/.test(v)
  materialError.value = ok ? '' : '只能以 260/262/280 开头'
  return ok
}
function fmtNum(v: number | null | undefined, digits=3) {
  if (v == null || Number.isNaN(v)) return '-'
  return Number(v).toFixed(digits)
}

/* 联动：物料/时间变化 → 刷新 工单/机台/工站 */
watch([() => q.value.part_no, () => q.value.start_date, () => q.value.end_date, () => q.value.sites], async () => {
  if (!validPartNo(q.value.part_no) || !q.value.start_date || !q.value.end_date) return
  await Promise.all([fetchWorkorders(), fetchStations()])
})

// 是否满足“可以加载/选择机台”的条件：只看 物料号 + 时间 + 工单
const readyForMachines = computed(() => {
  const hasPart = validPartNo(q.value.part_no)
  const hasTime = !!q.value.start_date && !!q.value.end_date
  const hasWO   = Array.isArray(q.value.workorders)
    ? q.value.workorders.length > 0   // 空数组不算
    : !!q.value.workorders            // 字符串/单值
  return hasPart && hasTime && hasWO
})

// 依赖里保留 sites：站点变更也会刷新机台；但 gating 仍只看三项
watch(
  [
    () => q.value.part_no,
    () => q.value.start_date,
    () => q.value.end_date,
    () => q.value.workorders,
    () => q.value.sites,             // 仅用于触发刷新，不参与 gating
  ],
  async () => {
    if (!readyForMachines.value) {
      // 不满足条件：清空机台候选与已选
      machineOpts.value = []            // 你的机台选项列表变量
      q.value.machines = undefined    // 你的机台选中值字段
      return
    }
    await fetchMachines()
  },
  { immediate: true }
)

// （可选）下拉禁用，避免误选
// <el-select v-model="q.machine" :options="machines" :disabled="!readyForMachines" />


async function fetchStations() {
  const { data } = await axios.post('/analysis/type1/meta/stations', {
    part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites
  })
  stationOpts.value = data || []
  q.value.station = ''; q.value.parameter_type = ''; paramOpts.value = []
}
async function fetchParams() {
  if (!q.value.station) { paramOpts.value = []; return }
  const { data } = await axios.post('/analysis/type1/meta/params-by-station', {
    station: q.value.station, part_no: q.value.part_no,
    start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites
  })
  paramOpts.value = data || []
}
async function fetchWorkorders() {
  const { data } = await axios.post('/analysis/type1/meta/workorders', {
    part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites
  })
  workorderOpts.value = data || []
}
async function fetchMachines() {
  const { data } = await axios.post('/analysis/type1/meta/machines', {
    part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date),
    workorders: q.value.workorders, sites: q.value.sites
  })
  machineOpts.value = data || []
}

/* 查询 */
async function onSearch() {
  if (!q.value.parameter_type || !q.value.start_date || !q.value.end_date || !validPartNo(q.value.part_no)) {
    ElMessage.warning('请完整填写参数类型/时间，物料号需以 260/262/280 开头'); return
  }
  if (!q.value.station) { ElMessage.warning('工站必选'); return }
  if (daysDiff(q.value.start_date, q.value.end_date) > 31) {
    ElMessage.warning('时间范围不得超过 31 天'); return
  }
  if (q.value.type_choice === '工单' && (!q.value.workorders?.length)) {
    ElMessage.warning('类型为 BY 工单 时必须选择工单'); return
  }
  if (q.value.type_choice === '机台' && (!q.value.machines?.length)) {
    ElMessage.warning('类型为 BY 机台 时必须选择机台'); return
  }
  if (q.value.type_choice === '通道' && (!q.value.channels?.length)) {
    ElMessage.warning('类型为 BY 通道 时必须选择通道'); return
  }
  if (q.value.type_choice === 'wafer' && (!q.value.wafer_types?.length)) {
    ElMessage.warning('BY wafer 时请至少选择 1 个 Wafer 类型'); return
  }
  const payload = {
    type_choice: q.value.type_choice,
    parameter_type: q.value.parameter_type,
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    part_no: q.value.part_no,
    filter_outliers: q.value.filter_outliers,
    sites: q.value.sites,
    station: q.value.station,
    workorders: q.value.workorders,
    machines: q.value.machines,
    channels: q.value.channels,
    wafer_types: q.value.wafer_types,
    temps: q.value.temps,               // ← 新增
  }
  const payloadLog = JSON.parse(JSON.stringify(payload))
  console.log('[Type1 payload]', payloadLog)
  loading.value = true
  try {
    // 1) 新接口：拿到箱线图“原始数据”
    const [boxResp, tableResp] = await Promise.all([
      axios.post('/analysis/type1/boxplot-data', payload),
      axios.post('/analysis/type1/table', payload),
    ])

    const bp = boxResp.data as {
      parameter_type: string
      x_field: string
      categories: string[]
      raw: number[][]
      stats: Array<{category:string; count:number; min:number; q1:number; median:number; q3:number; max:number; mean:number; std:number; cpk:number|null}>
      spec: {usl:number|null; lsl:number|null}
      global: {mean:number|null; std:number|null; cpk:number|null; count:number}
      points_by_temp: Record<string, Array<[number, number]>>
    }
    console.log('[boxplot-data resp]', boxResp.data)
    console.log('[table resp len]', Array.isArray(tableResp.data) ? tableResp.data.length : tableResp.data)
    if (!bp || !bp.categories || bp.categories.length === 0) {
      chartOption.value = null
      tableData.value = Array.isArray(tableResp.data) ? tableResp.data : []
      ElMessage.info('筛选条件下没有图表数据，请检查工站/参数类型/时间/物料号/工单/机台/通道等过滤')
      return
    }
    // —— 统计数据供右侧 & 下方使用 ——
    rightStats.value = {
      usl: bp.spec.usl, lsl: bp.spec.lsl,
      mean: bp.global.mean, std: bp.global.std, cpk: bp.global.cpk, count: bp.global.count
    }
    bottomStats.value = bp.stats.map(s => ({
      category: s.category, mean: s.mean, std: s.std, cpk: s.cpk ?? null, count: s.count
    }))

    // —— 五数数据（箱体）——
    // const boxData = bp.stats.map(s => [s.min, s.q1, s.median, s.q3, s.max])
    const boxData = bp.stats.map(s => [
      Number(s.min), Number(s.q1), Number(s.median), Number(s.q3), Number(s.max)
    ])

    // —— 温度散点 series：每个温度一条 ——
    const scatterSeries = Object.entries(bp.points_by_temp).map(([t, pts]) => ({
      name: `T=${t}`,
      type: 'scatter',
      data: pts,
      symbolSize: 4,
      itemStyle: { opacity: 0.55 }
    }))
        // 4.1 类目与长度
    const cats = Array.isArray(bp.categories) ? bp.categories.map(String) : []
    const categories: string[] = (bp as any)?.categories?.map(String) ?? cats ?? []
    const totalCats = categories.length
    const SHOW_INIT = 120
    const startValue = Math.max(0, totalCats - Math.min(SHOW_INIT, totalCats))
    const endValue   = Math.max(0, totalCats - 1)
    chartOption.value = {
      title: {
        text: `${bp.parameter_type}  @  ${bp.x_field}`,
        left: 12, top: 6,
        textStyle: { fontSize: 14, fontWeight: 600, color: '#2B2F3A' }
      },
      legend: {
        top: 6, right: 12,
        data: ['箱型', ...Object.keys(bp.points_by_temp).map(t => `T=${t}`)],
        icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { fontSize: 12 }
      },
      grid: { left: 52, right: 20, top: 56, bottom: 70 },
      tooltip: { trigger: 'item' },
      xAxis: {
        type: 'category',
        data: bp.categories,
        boundaryGap: true,
        axisLabel: { rotate: 28, margin: 14 }
      },
      yAxis: { type: 'value', name: bp.parameter_type },
      dataZoom: [
        { type: 'slider', startValue, endValue, height: 22, bottom: 40 },
        { type: 'inside', startValue, endValue },
      ],
      series: [
        {
          name: '箱型',
          type: 'boxplot',
          data: boxData,
          // 黄色规格线
          markLine: (bp.spec.usl != null || bp.spec.lsl != null) ? {
            symbol: 'none',
            lineStyle: { color: '#f6ad55', width: 1.2 },
            label: { formatter: ({data}) => data.name ?? '' },
            data: [
              ...(bp.spec.usl != null ? [{ yAxis: bp.spec.usl, name: '规格上限' }] : []),
              ...(bp.spec.lsl != null ? [{ yAxis: bp.spec.lsl, name: '规格下限' }] : []),
            ]
          } : undefined
        },
        ...scatterSeries
      ]
    }

    tableData.value = Array.isArray(tableResp.data) ? tableResp.data : []
    ElMessage.success(`查询到 ${tableData.value.length} 条记录`)
  } finally {
    loading.value = false
  }
}

/* 重置 */
function onReset() {
  q.value = {
      type_choice: '人员',
      sites: SITE_OPTIONS.map(s => s.value),
      part_no: '',
      filter_outliers: false,
      station: '',
      parameter_type: '',
      start_date: '',
      end_date: '',
      workorders: [] as string[],
      machines: [] as string[],
      channels: [] as number[],
      wafer_types: [] as string[],
      temps: TEMP_OPTIONS.map(t => t.value),
  }

  chartOption.value = null
  stationOpts.value = []; paramOpts.value = []; workorderOpts.value = []; machineOpts.value = []
  tableData.value = [];
}

/* 导出 */
const EXPORT_HEADERS = [
  'row_no','PART_NO','SN','WorkOrder','Station','Operator',
  'WAFER','Temp','CH','ItemName','ItemVal','End_Time'
]
function exportExcel() {
  if (!tableData.value?.length) { ElMessage.info('暂无数据可导出'); return }
  const ws = XLSX.utils.json_to_sheet(tableData.value, { header: EXPORT_HEADERS })
  ws['A1'].v = '序号'
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'Sheet1')
  XLSX.writeFile(wb, `分析结果_${Date.now()}.xlsx`)
}
</script>

<style scoped>
/* 两列布局：左图卡 + 右参数卡 */
.grid-2 {
  display: grid;
  grid-template-columns: 1fr 300px;  /* 左边图表自适应，右边参数卡固定宽度 */
  gap: 12px;
}
.query-actions{
  /* 让这一行占满，并把内容靠右 */
  width: 100%;
  text-align: right;          /* 通用、兼容性最好 */
  margin-top: 8px;            /* 和上面表单留点间距 */
}
/* 右侧管控参数：灰色斑马纹 + 数值右对齐 */
.right-stats .rs-body > .rs-row {
  display: grid;
  grid-template-columns: 1.6fr 1fr;
  align-items: center;
  padding: 8px 12px;
  border-bottom: 1px solid #e5e7eb; /* 灰色分隔线 */
  font-size: 12px;
  background: #ffffff;               /* 偶数行底色 */
}
.right-stats .rs-body > .rs-row:nth-child(odd) {
  background: #f6f7f8;               /* 奇数行底色（灰） */
}
.right-stats .rs-body > .rs-row :first-child {
  color: #6b7280;                    /* 标签灰 */
}
.right-stats .rs-body > .rs-row :last-child {
  font-weight: 600;
  color: #1f2937;                    /* 数值深灰 */
  justify-self: end;                 /* 数值右对齐，避免错行 */
}

/* 下方分类统计：表头灰底 + 灰色斑马纹 */
.bottom-stats .bs-row.head {
  display: grid;
  grid-template-columns: 2.5fr 1.2fr 1.2fr 1fr 1fr;
  padding: 8px 12px;
  font-size: 12px;
  background: #f3f4f6;               /* 表头灰底 */
  color: #374151;
  font-weight: 600;
  border-bottom: 1px solid #e5e7eb;
}
.bottom-stats .bs-body > .bs-row {
  display: grid;
  grid-template-columns: 2.5fr 1.2fr 1.2fr 1fr 1fr;
  padding: 8px 12px;
  font-size: 12px;
  align-items: center;
  border-top: 1px solid #e5e7eb;
  background: #ffffff;               /* 偶数行底色 */
}
.bottom-stats .bs-body > .bs-row:nth-child(odd) {
  background: #f6f7f8;               /* 奇数行灰底 */
}
.bottom-stats .bs-body .cat {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* 卡片统一外观 */
.result-card, .stats-card, .table-like-card {
  margin-top: 12px;
}
</style>




<!-- App.vue -->
<style>
/* 全局：浅灰背景 */
:root{
  /* Element Plus 页面背景变量 */
  --el-bg-color-page: #f5f7fa;  /* 或 #f4f6f8、#f2f3f5 */
}
body{
  background: var(--el-bg-color-page);
}

.query-form .el-form-item__label { white-space: nowrap; }
.nowrap { white-space: nowrap; }
.chart-echarts{ width: 100%; height: 420px; }
/* 卡片更“突出”一些 */
.el-card{
  border-radius: 10px;
  border: 1px solid #e9ecef;
  box-shadow: 0 6px 18px rgba(0,0,0,0.06);
}
.el-card__header{
  background: #fff;
  border-bottom-color: #eff2f5;
  font-weight: 600;
}
</style>
