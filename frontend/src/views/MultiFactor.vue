<template>
  <div class="page-wrap">
    <!-- 查询模块 -->
    <el-card class="query-card" shadow="never">
      <template #header><div class="card-title">多因子测试数据查询</div></template>

      <el-form label-width="96px" class="query-form">
        <el-row :gutter="16">
          <!-- 类型 -->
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

          <!-- 厂区 -->
          <el-col :span="6">
            <el-form-item label="厂区">
              <el-select v-model="q.sites" multiple collapse-tags collapse-tags-tooltip placeholder="选择厂区" style="width:100%">
                <el-option v-for="s in SITE_OPTIONS" :key="s.value" :label="s.label" :value="s.value" />
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 物料号 -->
          <el-col :span="6">
            <el-form-item label="物料号" :error="materialError" required>
              <el-input v-model.trim="q.part_no" placeholder="260/262/280 开头" />
            </el-form-item>
          </el-col>

          <!-- 是否过滤异常值 -->
          <el-col :span="6">
            <el-form-item :label-width="130" required>
              <template #label><span class="nowrap">是否过滤异常值</span></template>
              <el-select v-model="q.filter_outliers" style="width:100%">
                <el-option label="否" :value="false"/>
                <el-option label="是" :value="true"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 开始/结束日期 -->
          <el-col :span="6">
            <el-form-item label="开始日期" required>
              <el-date-picker v-model="q.start_date" type="date" placeholder="起始时间 ≤ 1个月" :disabled-date="disableAfterEnd" style="width:100%"/>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="结束日期" required>
              <el-date-picker v-model="q.end_date" type="date" placeholder="起始时间 ≤ 1个月" :disabled-date="disableBeforeStart" style="width:100%"/>
            </el-form-item>
          </el-col>

          <!-- 工单 -->
          <el-col :span="12">
            <el-form-item label="工单" :required="q.type_choice==='工单'">
              <el-select
                v-model="q.workorders"
                multiple :multiple-limit="10"
                collapse-tags collapse-tags-tooltip
                filterable
                placeholder="按物料+时间联动"
                style="width:100%"
              >
                <el-option v-for="w in workorderOpts" :key="w" :label="w" :value="w"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 机台 -->
          <el-col :span="12">
            <el-form-item label="测试机台" :required="q.type_choice==='机台'">
              <el-select
                v-model="q.machines"
                multiple :multiple-limit="10"
                collapse-tags collapse-tags-tooltip
                filterable
                placeholder="按物料/时间/工单联动"
                style="width:100%"
              >
                <el-option v-for="m in machineOpts" :key="m" :label="m" :value="m"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 通道 -->
          <el-col :span="8">
            <el-form-item label="通道" :required="q.type_choice==='通道'">
              <el-select v-model="q.channels" multiple collapse-tags collapse-tags-tooltip placeholder="可多选" style="width:100%">
                <el-option v-for="c in CH_OPTIONS" :key="c" :label="String(c)" :value="c"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 温度 -->
          <el-col :span="8">
            <el-form-item label="温度">
              <el-select v-model="q.temps" multiple collapse-tags collapse-tags-tooltip filterable placeholder="多选温度" style="width:100%">
                <el-option v-for="t in TEMP_OPTIONS" :key="t.value" :label="t.label" :value="t.value"/>
              </el-select>
            </el-form-item>
          </el-col>


          <!-- WaferType -->
          <el-col :span="8">
            <el-form-item label="WaferType">
              <el-select v-model="q.wafer_types" multiple collapse-tags collapse-tags-tooltip filterable placeholder="多选" style="width:100%">
                <el-option v-for="t in WAFER_TYPES" :key="t" :label="t" :value="t"/>
              </el-select>
            </el-form-item>
          </el-col>

          <!-- 因子数量 -->
          <el-col :span="6">
            <el-form-item label="因子数量" required>
              <el-select v-model="q.factor_count" style="width:100%">
                <el-option v-for="n in [2,3,4,5]" :key="n" :label="String(n)" :value="n"/>
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 因子组：工站i + 参数类型i -->
        <el-row v-for="(fx,idx) in factorList" :key="idx" :gutter="16">
          <el-col :span="8">
            <el-form-item :label="`工站 ${idx+1}`" required>
              <el-select v-model="fx.station" placeholder="选择工站" style="width:100%" @change="() => onStationChange(idx)">
                <el-option v-for="s in stationOpts" :key="`${idx}-${s}`" :label="s" :value="s"/>
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item :label="`参数类型 ${idx+1}`" required>
              <el-select v-model="fx.parameter_type" placeholder="参数类型" style="width:100%">
                <el-option v-for="p in paramOptsList[idx]" :key="`${idx}-${p}`" :label="p" :value="p"/>
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 右下角按钮 -->
        <div class="query-actions">
          <el-button @click="onReset">重置</el-button>
          <el-button @click="exportExcel">导出</el-button>
          <el-button type="primary" @click="onSearch">查询</el-button>
        </div>
      </el-form>
    </el-card>

    <el-card class="result-card" shadow="never">
      <template #header><div class="card-title">多因子箱型图</div></template>

      <div class="chart-side-wrap">
        <!-- 左：图表 -->
        <v-chart
          v-if="chartReady"
          :key="chartKey"
          :option="chartOption"
          autoresize
          :update-options="{ notMerge: true, replaceMerge: ['xAxis','series','dataZoom'] }"
          class="chart-echarts"
        />
        <el-empty v-else description="暂无图表" />

        <!-- 右：全局管控参数 -->
        <div class="global-panel" v-if="panel.sample_count !== null">
          <div class="panel-title">全局管控参数</div>
          <el-table
            :data="[
              { k:'样本数', v: panel.sample_count ?? '-' },
              { k:'规格下限(LSL)', v: panel.spec_min ?? '-' },
              { k:'规格上限(USL)', v: panel.spec_max ?? '-' },
              { k:'均值(Mean)', v: fmtNum(panel.global_mean) },
              { k:'标准差(Std)', v: fmtNum(panel.global_std) },
              { k:'CPK(临时)', v: fmtNum(panel.global_cpk) },
            ]"
            size="small"
            border
            stripe
            :show-header="false"
            class="panel-table"
          >
            <el-table-column prop="k" width="120" />
            <el-table-column prop="v" />
          </el-table>
        </div>
      </div>
    </el-card>


    <!-- 数据表模块 -->
    <el-card class="table-card" shadow="never">
      <template #header><div class="card-title">明细数据</div></template>
      <el-table
        :data="pagedData"
        border
        stripe
        size="small"
        style="width:100%"
        v-loading="loading"
      >
        <el-table-column prop="row_no"    label="序号" width="70" fixed="left"/>
        <el-table-column prop="PART_NO"   label="物料号" width="100"/>
        <el-table-column prop="SN"        label="SN" width="160"/>
        <el-table-column prop="WorkOrder" label="工单号" width="120"/>
        <el-table-column prop="Station"   label="工站" width="120"/>
        <el-table-column prop="Operator"  label="人员" width="80"/>

        <!-- 固定 6 列 WaferType -->
        <el-table-column prop="TIA"       label="TIA"   width="80"/>
        <el-table-column prop="PIC"       label="PIC"   width="80"/>
        <el-table-column prop="Laser"     label="Laser" width="80"/>
        <el-table-column prop="PD"        label="PD"    width="80"/>
        <el-table-column prop="PCBA"      label="PCBA"  width="80"/>
        <el-table-column prop="DSP"       label="DSP"   width="80"/>

        <!-- 动态参数列（后端 param_cols 顺序） -->
        <el-table-column
          v-for="c in tableParamCols"
          :key="c"
          :prop="c"
          :label="c"
          width="140"
        />

        <el-table-column prop="Temp"      label="温度" width="80"/>
        <el-table-column prop="CH"        label="通道" width="80"/>
        <el-table-column prop="EndTime"   label="测试时间" width="180"/>
      </el-table>

      <div class="table-pagination">
        <el-pagination
          background
          layout="sizes, prev, pager, next, jumper, total"
          :total="tableData.length"
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="pageSizes"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import axios from 'axios'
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


/** 常量 **/
const SITE_OPTIONS = [
  { label:'苏州', value:'苏州' }, { label:'泰国', value:'泰国' },
  { label:'铜陵', value:'铜陵' }, { label:'台湾', value:'台湾' },
]
const CH_OPTIONS   = Array.from({ length: 16 }, (_, i) => i + 1)
const TEMP_OPTIONS = [
  {label:'低', value:'0.000'}, {label:'中', value:'25.000'}, {label:'高', value:'55.000'}
]  // 可按需调整
const WAFER_TYPES  = ['TIA','PIC','Laser','PD','PCBA','DSP']

/** 查询状态 **/
const q = ref({
  type_choice: '人员',
  sites: SITE_OPTIONS.map(s => s.value),
  part_no: '',
  filter_outliers: false,
  start_date: '',
  end_date: '',
  factor_count: 2,                // 2-5
  workorders: [] as string[],
  machines: [] as string[],
  channels: [] as number[],
  wafer_types: [] as string[],
  temps: [] as string[],
})


const panel = ref({
  sample_count: null as number | null,
  spec_min: null as number | null,
  spec_max: null as number | null,
  global_mean: null as number | null,
  global_std: null as number | null,
  global_cpk: null as number | null,
})
function fmtNum(v: any) {
  return (v === null || v === undefined || Number.isNaN(v)) ? '-' : Number(v).toFixed(4)
}

/** 因子组（工站+参数类型） **/
type Factor = { station: string; parameter_type: string }
const factorList    = ref<Factor[]>([{station:'', parameter_type:''},{station:'', parameter_type:''}])
const paramOptsList = ref<string[][]>([[],[]])   // 每个因子的参数候选

/** 其它下拉数据 **/
const stationOpts   = ref<string[]>([])
const workorderOpts = ref<string[]>([])
const machineOpts   = ref<string[]>([])

/** 结果数据 **/
const chartOption = ref<any | null>(null)
const chartReady  = ref(false)
const chartKey    = ref(0)
const tableData     = ref<any[]>([])
const tableParamCols= ref<string[]>([])

// —— 新增：横轴显示与抽样阈值 ——
// 初始只展示最后 SHOW_INIT 个类目（滑块可看其它）
const SHOW_INIT = 120
// 类目超过 HARD_CAP 时进行步长抽样，避免过载导致空白
const HARD_CAP  = 1500

/** UI 状态 **/
const loading       = ref(false)
const materialError = ref('')

/** 分页 **/
const pageSizes   = [20, 50, 100, 200]
const pageSize    = ref(50)
const currentPage = ref(1)
const pagedData   = computed(()=>{
  const s = (currentPage.value - 1) * pageSize.value
  return tableData.value.slice(s, s + pageSize.value)
})

/** 工具 **/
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

/** 因子数量变化 → 同步 factorList/paramOptsList 长度 **/
watch(() => q.value.factor_count, (n) => {
  const cnt = Math.min(5, Math.max(2, Number(n || 2)))
  // 调整因子数组长度
  while (factorList.value.length < cnt) {
    factorList.value.push({ station:'', parameter_type:'' })
    paramOptsList.value.push([])
  }
  while (factorList.value.length > cnt) {
    factorList.value.pop()
    paramOptsList.value.pop()
  }
})

/** 物料/时间/厂区变化 → 联动 工站 / 工单 / 机台 **/
watch([() => q.value.part_no, () => q.value.start_date, () => q.value.end_date, () => q.value.sites], async () => {
  if (!validPartNo(q.value.part_no) || !q.value.start_date || !q.value.end_date) return

  // 工站
  const st = await axios.post('/analysis/type1/meta/stations', {
    part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites
  })
  stationOpts.value = st.data || []
  // 清空各因子的选择与参数候选
  factorList.value.forEach((fx, i) => { fx.station = ''; fx.parameter_type = ''; paramOptsList.value[i] = [] })

  // 工单
  const wos = await axios.post('/analysis/type1/meta/workorders', {
    part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites
  })
  workorderOpts.value = wos.data || []

  // 机台
  const mcs = await axios.post('/analysis/type1/meta/machines', {
    part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date),
    workorders: q.value.workorders, sites: q.value.sites
  })
  machineOpts.value = mcs.data || []
})

/** 单个因子：工站变化 → 参数类型 **/
async function onStationChange(idx: number) {
  const st = factorList.value[idx].station
  if (!st || !q.value.part_no || !q.value.start_date || !q.value.end_date) { paramOptsList.value[idx] = []; return }
  const { data } = await axios.post('/analysis/type1/meta/params-by-station', {
    station: st, part_no: q.value.part_no, start_date: fmt(q.value.start_date), end_date: fmt(q.value.end_date), sites: q.value.sites
  })
  paramOptsList.value[idx] = data || []
  factorList.value[idx].parameter_type = ''
}

/** 查询 **/
async function onSearch() {
  // —— 1) 基本校验，与现有逻辑一致 ——
  if (!q.value.start_date || !q.value.end_date || !validPartNo(q.value.part_no)) {
    ElMessage.warning('请完整填写时间与物料（260/262/280开头）'); return
  }
  if (daysDiff(q.value.start_date, q.value.end_date) > 31) {
    ElMessage.warning('时间范围不得超过 31 天'); return
  }
  if (factorList.value.some(f => !f.station || !f.parameter_type)) {
    ElMessage.warning('请为每个因子选择工站与参数类型'); return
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

  // —— 2) 组装 payload ——
  const payload = {
    type_choice: q.value.type_choice,
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    part_no: q.value.part_no,
    sites: q.value.sites,
    filter_outliers: q.value.filter_outliers,
    workorders: q.value.workorders,
    machines: q.value.machines,
    channels: q.value.channels,
    wafer_types: q.value.wafer_types,
    temps: q.value.temps,
    factors: factorList.value.map(f => ({ station: f.station, parameter_type: f.parameter_type })),
  }

  loading.value = true
  try {
    const [boxResp, tableResp] = await Promise.all([
      axios.post('/analysis/type2/boxplot-data', payload),
      axios.post('/analysis/type2/table', payload),
    ])

    type BoxSeries = { name: string; data: (number[] | null)[] }
    const bp = (boxResp.data || {}) as {
      x_field?: string
      categories?: string[]
      series?: BoxSeries[]
      outliers_by_factor?: Array<{ name: string; points: [number, number][] }>
      spec_min?: number | null
      spec_max?: number | null
      global_mean?: number | null
      global_std?: number | null
      global_cpk?: number | null
      sample_count?: number | null
      pivot_params?: string[]
    }

    // 右侧全局面板
    if (panel) {
      panel.value = {
        sample_count: bp.sample_count ?? null,
        spec_min: bp.spec_min ?? null,
        spec_max: bp.spec_max ?? null,
        global_mean: bp.global_mean ?? null,
        global_std: bp.global_std ?? null,
        global_cpk: bp.global_cpk ?? null,
      }
    }

    // 4.1 类目与长度
    const cats = Array.isArray(bp.categories) ? bp.categories.map(String) : []
    const L = cats.length

    // 4.2 规范化五数：只接受全为有效数的五元组，否则视为无效
    const normFive = (a: any): [number, number, number, number, number] | null => {
      if (!Array.isArray(a) || a.length !== 5) return null
      const b = a.map((v: any) => Number(v))
      return b.every((n: number) => Number.isFinite(n)) ? (b as any) : null
    }

    // 4.3 生成箱线系列：对齐类目长度 + 将 null 转为 [NaN,NaN,NaN,NaN,NaN]
    const NAN5: [number, number, number, number, number] = [NaN, NaN, NaN, NaN, NaN]
    let rawSeries = (bp.series || [])
      .map((s) => {
        let d = (s.data || []).map(normFive)
        if (L > 0) {
          if (d.length < L) d = d.concat(Array(L - d.length).fill(null))
          else if (d.length > L) d = d.slice(0, L)
        }
        const safeData = d.map(v => v ?? NAN5) // 关键修复：不再给 ECharts 传 null
        return {
          name: s.name,
          type: 'boxplot' as const,
          data: safeData,
          boxWidth: ['28%', '46%'],
          emphasis: { focus: 'series' }
        }
      })

    // 4.4 过滤掉“所有因子在该类目都为无效值”的横坐标（避免大量空刻度）
    const keepIdx: number[] = []
    for (let i = 0; i < L; i++) {
      let hasAny = false
      for (const s of rawSeries) {
        const t = s.data[i] as number[]
        if (Array.isArray(t) && t.some(v => Number.isFinite(v))) { hasAny = true; break }
      }
      if (hasAny) keepIdx.push(i)
    }

    if (keepIdx.length === 0 || rawSeries.length === 0) {
      chartOption.value = null
      chartReady && (chartReady.value = false)
    } else {
      // 将筛选后的横坐标与系列对齐
      const idxMap = new Map<number, number>() // oldIndex -> newIndex
      keepIdx.forEach((oldIdx, newIdx) => idxMap.set(oldIdx, newIdx))

      let cats0 = keepIdx.map(i => cats[i])
      let series0 = rawSeries.map(s => ({ ...s, data: keepIdx.map(i => s.data[i]) }))

      // 同步重映射离群点索引
      let outliers0 = (bp.outliers_by_factor || []).map(o => {
        const pts: [number, number][] = []
        for (const [x, y] of (o.points || [])) {
          const mapped = idxMap.get(x)
          if (mapped != null) pts.push([mapped, y])
        }
        return { name: o.name, points: pts }
      })

      // 4.5 类目过多时做抽样降载（抽样后同步重映射离群点）
      const HARD_CAP = 1500
      const SHOW_INIT = 120

      let cats2 = cats0
      let series2 = series0
      let outliers2 = outliers0

      if (cats0.length > HARD_CAP) {
        const stride = Math.ceil(cats0.length / HARD_CAP)
        const pickIdx: number[] = []
        for (let i = 0; i < cats0.length; i += stride) pickIdx.push(i)

        const pickArr = <T,>(arr: T[]) => pickIdx.map(i => (arr[i] ?? (Array.isArray(arr[0]) ? NAN5 : null)))
        cats2   = pickIdx.map(i => cats0[i])
        series2 = series0.map(s => ({ ...s, data: pickArr(s.data as any) }))

        const pickSet = new Set(pickIdx)
        outliers2 = outliers0.map(o => {
          const pts = o.points
            .filter(([x]) => pickSet.has(x))
            .map(([x, y]) => [pickIdx.indexOf(x), y] as [number, number])
          return { name: o.name, points: pts }
        })
      }

      // 4.6 初始窗口（靠近末端，便于看最新数据）
      const totalCats = cats2.length
      const win = Math.min(SHOW_INIT, totalCats)
      const startValue = Math.max(0, totalCats - win)
      const endValue   = Math.max(0, totalCats - 1)

      // 4.7 散点：每个因子一条
      const scatterSeries = outliers2
        .filter(o => Array.isArray(o.points) && o.points.length)
        .map(o => ({
          name: `离群点-${o.name}`,
          type: 'scatter' as const,
          data: o.points,             // [[xIndex, value], ...]
          symbolSize: 5,
          tooltip: { valueFormatter: (v: any) => String(v) }
        }))

      // 4.8 第一条箱线添加规格线（黄色）
      if (series2.length && (bp.spec_min != null || bp.spec_max != null)) {
        (series2[0] as any).markLine = {
          symbol: 'none',
          lineStyle: { color: '#f0b400', width: 1.5, type: 'solid' },
          label: { formatter: ({ value }: any) => (value != null ? String(value) : '') },
          data: [
            ...(bp.spec_min != null ? [{ yAxis: bp.spec_min }] : []),
            ...(bp.spec_max != null ? [{ yAxis: bp.spec_max }] : []),
          ]
        }
      }

      // 4.9 出图
      chartReady && (chartReady.value = false)
      chartOption.value = {
        title: { text: `多因子箱型图${bp.x_field ? `（${bp.x_field}）` : ''}`, left: 'left' },
        tooltip: { trigger: 'item', confine: true },
        legend: { top: 8 },
        grid: { left: 48, right: 20, top: 48, bottom: 80 },
        xAxis: { type: 'category', data: cats2, boundaryGap: true, axisLabel: { rotate: 28 } },
        yAxis: { type: 'value' },
        dataZoom: [
          { type: 'slider', startValue, endValue, height: 22, bottom: 40 },
          { type: 'inside', startValue, endValue },
        ],
        series: [
          ...series2,
          ...scatterSeries
        ]
      }
      chartKey && (chartKey.value += 1)
      chartReady && (chartReady.value = true)
    }

    // ====== 5) 表格数据：保持与你现有实现一致 ======
    const tr = tableResp.data || {}
    tableData.value      = Array.isArray(tr.rows) ? tr.rows : (Array.isArray(tr) ? tr : [])
    tableParamCols.value = Array.isArray(tr.param_cols) ? tr.param_cols : (tableParamCols?.value ?? [])
    currentPage && (currentPage.value = 1)

    ElMessage.success(`查询成功：表格 ${tableData.value.length} 条`)
  } catch (err: any) {
    console.error(err)
    ElMessage.error(err?.response?.data?.detail || '查询失败')
    chartOption.value = null
    chartReady && (chartReady.value = false)
  } finally {
    loading.value = false
  }
}


/** 导出（全量） **/
function exportExcel() {
  if (!tableData.value?.length) { ElMessage.info('暂无数据可导出'); return }
  import('xlsx').then((XLSX) => {
    const headers = [
      'row_no','PART_NO','SN','WorkOrder','Station','Operator',
      ...WAFER_TYPES,            // 固定 6 列
      ...tableParamCols.value,   // 动态参数列
      'Temp','CH','EndTime'
    ]
    const ws = XLSX.utils.json_to_sheet(tableData.value, { header: headers })
    ws['A1'].v = '序号'
    const wb = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(wb, ws, 'Sheet1')
    XLSX.writeFile(wb, `多因子分析_${Date.now()}.xlsx`)
  })
}

/** 重置 **/
function onReset() {
  q.value = {
    type_choice: '人员',
    sites: SITE_OPTIONS.map(s => s.value),
    part_no: '',
    filter_outliers: false,
    start_date: '',
    end_date: '',
    factor_count: 2,
    workorders: [], machines: [], channels: [], wafer_types: [], temps: [],
  }
  factorList.value = [{ station: '', parameter_type: '' }, { station: '', parameter_type: '' }]
  paramOptsList.value = [[], []]
  stationOpts.value = []; workorderOpts.value = []; machineOpts.value = []
  tableData.value = []; tableParamCols.value = []
  chartOption.value = null
}
</script>

<style scoped>
.page-wrap { padding: 12px 16px 24px; }
.card-title { font-weight: 600; color: #2b2f3a; }
.query-card { margin-bottom: 16px; }
.query-form { position: relative; min-height: 140px; }
.query-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 6px; }
.result-card, .table-card { margin-top: 12px; }
.chart-echarts { width: 100%; height: 420px; }
.table-pagination { margin-top: 10px; display: flex; justify-content: flex-end; }
.nowrap { white-space: nowrap; }
</style>

<!-- 全局背景 & 卡片风格（与单因子页一致） -->
<style>
:root{ --el-bg-color-page:#f5f7fa; }
body{ background: var(--el-bg-color-page); }
.el-card{ border-radius:10px; border:1px solid #e9ecef; box-shadow:0 6px 18px rgba(0,0,0,0.06); }
.el-card__header{ background:#fff; border-bottom-color:#eff2f5; font-weight:600; }
</style>
