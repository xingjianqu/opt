<template>
  <div class="page-wrap">
    <!-- 查询模块 -->
    <el-card class="query-card" shadow="never">
      <template #header><div class="card-title">多因子散点图</div></template>

      <el-form label-width="88px" class="query-form">
        <el-row :gutter="16">
          <el-col :span="6">
            <el-form-item label="厂区">
              <el-select v-model="q.sites" multiple collapse-tags collapse-tags-tooltip placeholder="选择厂区" style="width:100%">
                <el-option v-for="s in SITE_OPTIONS" :key="s.value" :label="s.label" :value="s.value" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="物料号" :error="materialError" required>
              <el-input v-model.trim="q.part_no" placeholder="260/262/280 开头" />
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="开始日期" required>
              <el-date-picker v-model="q.start_date" type="date" :disabled-date="disableAfterEnd" style="width:100%" />
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="结束日期" required>
              <el-date-picker v-model="q.end_date" type="date" :disabled-date="disableBeforeStart" style="width:100%" />
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item :label-width="130">
              <template #label><span class="nowrap">是否过滤异常值</span></template>
              <el-select v-model="q.filter_outliers" style="width:100%">
                <el-option label="否" :value="false" />
                <el-option label="是" :value="true" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">X 轴</el-divider>
        <el-row :gutter="16">
          <el-col :span="6">
            <el-form-item label="工站" required>
              <el-select v-model="q.stationX" placeholder="选择工站" @change="fetchParamsX" style="width:100%">
                <el-option v-for="s in stationOpts" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="参数类型" required>
              <el-select v-model="q.paramX" placeholder="选择参数类型" style="width:100%">
                <el-option v-for="p in paramXOpts" :key="p" :label="p" :value="p" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left">Y 轴</el-divider>
        <el-row :gutter="16">
          <el-col :span="6">
            <el-form-item label="工站" required>
              <el-select v-model="q.stationY" placeholder="选择工站" @change="fetchParamsY" style="width:100%">
                <el-option v-for="s in stationOpts" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="参数类型" required>
              <el-select v-model="q.paramY" placeholder="选择参数类型" style="width:100%">
                <el-option v-for="p in paramYOpts" :key="p" :label="p" :value="p" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 右下角操作 -->
        <div class="query-actions">
          <el-button @click="onReset">重置</el-button>
          <el-button @click="exportExcel">导出</el-button>
          <el-button type="primary" @click="onSearch">查询</el-button>
        </div>
      </el-form>
    </el-card>

    <!-- 图表模块 -->
    <el-card class="result-card" shadow="never">
      <template #header><div class="card-title">图表分析</div></template>
      <v-chart v-if="chartOption" :option="chartOption" autoresize class="chart-echarts" />
      <el-empty v-else description="暂无图表" />
    </el-card>

    <!-- 明细表 -->
    <el-card class="table-card" shadow="never">
      <template #header><div class="card-title">明细数据</div></template>

      <el-table :data="pagedTable" border size="small" style="width:100%" v-loading="loading">
        <!-- 基本字段 -->
        <el-table-column prop="row_no"    label="序号" width="70" fixed="left" />
        <el-table-column prop="PART_NO"   label="物料号" width="110" />
        <el-table-column prop="SN"        label="SN" width="160" />
        <el-table-column prop="WorkOrder" label="工单号" width="120" />
        <el-table-column prop="Station"   label="工站" width="120" />
        <el-table-column prop="Operator"  label="人员" width="100" />
        <el-table-column prop="Temp"      label="温度" width="90" />
        <el-table-column prop="CH"        label="通道" width="80" />

        <!-- 动态：因子“参数类型”行转列（param_cols） -->
        <el-table-column
          v-for="p in tableParamCols"
          :key="'param-'+p"
          :prop="p"
          :label="p"
          width="120"
        />

        <!-- 固定：WAFER 六列 -->
        <el-table-column
          v-for="w in WAFER_COLS"
          :key="'wafer-'+w"
          :prop="w"
          :label="w"
          width="120"
        />

        <!-- 末尾时间 -->
        <el-table-column prop="EndTime"   label="测试时间" width="180" />
      </el-table>


      <div class="table-pagination">
        <el-select v-model="pageSize" size="small" style="width: 120px" @change="onPageSizeChange">
          <el-option :value="20"  label="每页 20 条" />
          <el-option :value="50"  label="每页 50 条" />
          <el-option :value="100" label="每页 100 条" />
          <el-option :value="200" label="每页 200 条" />
        </el-select>
        <el-pagination
          layout="prev, pager, next, jumper, total"
          :page-size="pageSize"
          :current-page="currentPage"
          :total="tableData.length"
          @current-change="(p:number)=>currentPage=p"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import axios from 'axios'
import * as XLSX from 'xlsx'
import { ElMessage } from 'element-plus'

import { use } from 'echarts/core'
import { ScatterChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, TitleComponent, DataZoomComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import VChart from 'vue-echarts'

use([ScatterChart, GridComponent, TooltipComponent, LegendComponent, TitleComponent, DataZoomComponent, CanvasRenderer])

const SITE_OPTIONS = [
  { label: '苏州', value: '苏州' },
  { label: '泰国', value: '泰国' },
  { label: '铜陵', value: '铜陵' },
  { label: '台湾', value: '台湾' }
]

/* 查询模型 */
const q = ref({
  sites: SITE_OPTIONS.map(s => s.value),
  part_no: '',
  start_date: '',
  end_date: '',
  filter_outliers: false,
  stationX: '',
  paramX: '',
  stationY: '',
  paramY: ''
})

/* 选项 */
const stationOpts = ref<string[]>([])
const paramXOpts  = ref<string[]>([])
const paramYOpts  = ref<string[]>([])

/* 结果 */
const chartOption = ref<any | null>(null)
const tableData   = ref<any[]>([])
const loading     = ref(false)
const materialError = ref('')

const WAFER_COLS = ['TIA', 'PIC', 'Laser', 'PD', 'PCBA', 'DSP']
// 动态的“因子参数行转列”列名（由后端返回 param_cols）
const tableParamCols = ref<string[]>([])
/* 表格分页 */
const currentPage = ref(1)
const pageSize    = ref(50)
const pagedTable  = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return tableData.value.slice(start, start + pageSize.value)
})
function onPageSizeChange() { currentPage.value = 1 }

/* 右下明细列头附加的文本（可为空） */
const meta = ref({
  x_label: '',
  y_label: '',
  x_param_label: 'X参数',
  y_param_label: 'Y参数',
  x_value_label: 'X值',
  y_value_label: 'Y值'
})

/* 工具函数 */
function fmt(d: any): string {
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

/* 联动：物料/时间/厂区变化 → 刷新工站列表 */
watch([() => q.value.part_no, () => q.value.start_date, () => q.value.end_date, () => q.value.sites], async () => {
  if (!validPartNo(q.value.part_no) || !q.value.start_date || !q.value.end_date) return
  await fetchStations()
})

async function fetchStations() {
  const { data } = await axios.post('/analysis/type1/meta/stations', {
    part_no: q.value.part_no,
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    sites: q.value.sites
  })
  stationOpts.value = data || []
  // 清空联动
  q.value.stationX = ''; q.value.paramX = ''; paramXOpts.value = []
  q.value.stationY = ''; q.value.paramY = ''; paramYOpts.value = []
}
async function fetchParamsX() {
  if (!q.value.stationX) { paramXOpts.value = []; return }
  const { data } = await axios.post('/analysis/type1/meta/params-by-station', {
    station: q.value.stationX,
    part_no: q.value.part_no,
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    sites: q.value.sites
  })
  paramXOpts.value = data || []
}
async function fetchParamsY() {
  if (!q.value.stationY) { paramYOpts.value = []; return }
  const { data } = await axios.post('/analysis/type1/meta/params-by-station', {
    station: q.value.stationY,
    part_no: q.value.part_no,
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    sites: q.value.sites
  })
  paramYOpts.value = data || []
}

/* 查询 */
async function onSearch() {
  if (!q.value.start_date || !q.value.end_date || !validPartNo(q.value.part_no)) {
    ElMessage.warning('请完整填写时间与物料（260/262/280 开头）'); return
  }
  if (daysDiff(q.value.start_date, q.value.end_date) > 31) {
    ElMessage.warning('时间范围不得超过 31 天'); return
  }
  if (!q.value.stationX || !q.value.paramX || !q.value.stationY || !q.value.paramY) {
    ElMessage.warning('请为 X/Y 轴选择工站与参数类型'); return
  }

  const payload = {
    sites: q.value.sites,
    part_no: q.value.part_no,
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    filter_outliers: q.value.filter_outliers,
    x: { station: q.value.stationX, parameter_type: q.value.paramX },
    y: { station: q.value.stationY, parameter_type: q.value.paramY }
  }

  loading.value = true
  try {
    const [scatterResp, tableResp] = await Promise.all([
      axios.post('/analysis/type4/scatter-data', payload),
      axios.post('/analysis/type4/table', payload)
    ])

    // === 解析散点数据 ===
    const sd = scatterResp.data || {}
    const title = `${sd.x_label || q.value.paramX} vs ${sd.y_label || q.value.paramY}`

    const markLineData: any[] = []
    if (sd.spec_min_x != null) markLineData.push({ xAxis: Number(sd.spec_min_x) })
    if (sd.spec_max_x != null) markLineData.push({ xAxis: Number(sd.spec_max_x) })
    if (sd.spec_min_y != null) markLineData.push({ yAxis: Number(sd.spec_min_y) })
    if (sd.spec_max_y != null) markLineData.push({ yAxis: Number(sd.spec_max_y) })

    const seriesScatter: any = {
      name: '散点',
      type: 'scatter',
      data: Array.isArray(sd.points) ? sd.points : [],
      symbolSize: 5,
      markLine: markLineData.length
        ? {
            symbol: 'none',
            lineStyle: { color: '#f0b400', width: 1.5 },
            data: markLineData
          }
        : undefined
    }

    chartOption.value = {
      title: { text: title, left: 'center' },
      tooltip: {
        trigger: 'item',
        formatter: (p: any) => {
          if (!p?.data || !Array.isArray(p.data)) return ''
          return `x: ${p.data[0]}<br/>y: ${p.data[1]}`
        }
      },
      legend: { top: 8 },
      grid: { left: 48, right: 40, top: 48, bottom: 80 },
      xAxis: { type: 'value', name: sd.x_label || q.value.paramX, scale: true },
      yAxis: { type: 'value', name: sd.y_label || q.value.paramY, scale: true },
      dataZoom: [
        { type: 'slider', xAxisIndex: 0, height: 22, bottom: 40 },
        { type: 'inside', xAxisIndex: 0 },
        { type: 'slider', yAxisIndex: 0, right: 8, width: 12 },
        { type: 'inside', yAxisIndex: 0 }
      ],
      series: [seriesScatter]
    }

    // === 表格 ===
// === 表格 ===
    const tr = tableResp.data || {}
    tableData.value      = Array.isArray(tr.rows) ? tr.rows : (Array.isArray(tr) ? tr : [])
    tableParamCols.value = Array.isArray(tr.param_cols) ? tr.param_cols : []   // ← 新增：动态参数列
    currentPage.value    = 1

    ElMessage.success(`查询成功：表格 ${tableData.value.length} 条`)
  } catch (e: any) {
    console.error(e)
    ElMessage.error(e?.response?.data?.detail || '查询失败')
    chartOption.value = null
  } finally {
    loading.value = false
  }
}

/* 重置 */
function onReset() {
  q.value = {
    sites: SITE_OPTIONS.map(s => s.value),
    part_no: '',
    start_date: '',
    end_date: '',
    filter_outliers: false,
    stationX: '',
    paramX: '',
    stationY: '',
    paramY: ''
  }
  stationOpts.value = []; paramXOpts.value = []; paramYOpts.value = []
  tableData.value = []; chartOption.value = null; currentPage.value = 1
}

/* 导出 */
function exportExcel() {
  if (!tableData.value?.length) { ElMessage.info('暂无数据可导出'); return }

  // 基础列 + 动态参数列 + 固定 WAFER 列 + 时间
  const base = ['row_no','PART_NO','SN','WorkOrder','Station','Operator','Temp','CH']
  const headers = [...base, ...tableParamCols.value, ...WAFER_COLS, 'EndTime']

  const ws = XLSX.utils.json_to_sheet(tableData.value, { header: headers })
  // 可改中文表头：示例把 row_no 改为 “序号”
  ws['A1'] && (ws['A1'].v = '序号')

  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'Sheet1')
  XLSX.writeFile(wb, `散点明细_${Date.now()}.xlsx`)
}

</script>

<style scoped>
.page-wrap { padding: 12px 16px 24px; }
.card-title { font-weight: 600; color: #2b2f3a; }
.query-card { margin-bottom: 16px; }
.query-form { position: relative; min-height: 140px; }
.query-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 4px; }
.result-card, .table-card { margin-top: 12px; }
.chart-echarts { width: 100%; height: 460px; }
.table-pagination {
  margin-top: 10px;
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: flex-end;
}
.nowrap { white-space: nowrap; }
</style>

<!-- 全局（与您现有页面一致的浅灰背景&卡片样式） -->
<style>
:root{ --el-bg-color-page:#f5f7fa; }
body{ background: var(--el-bg-color-page); }
.el-card{ border-radius: 10px; border:1px solid #e9ecef; box-shadow:0 6px 18px rgba(0,0,0,.06); }
.el-card__header{ background:#fff; border-bottom-color:#eff2f5; font-weight:600; }
</style>
