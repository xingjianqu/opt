<template>
  <div class="page-wrap">
    <!-- ============ 查询模块 ============ -->
    <el-card class="query-card" shadow="never">
      <template #header><div class="card-title">多因子直方图 · 测试数据查询</div></template>

      <el-form label-width="92px" class="query-form">
        <el-row :gutter="16">
          <el-col :span="4">
            <el-form-item label="厂区">
              <el-select v-model="q.sites" multiple collapse-tags collapse-tags-tooltip placeholder="选择厂区" style="width:100%">
                <el-option v-for="s in SITE_OPTIONS" :key="s.value" :label="s.label" :value="s.value" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="4">
            <el-form-item label="物料号" :error="materialError" required>
              <el-input v-model.trim="q.part_no" placeholder="仅支持 260/262/280 开头" />
            </el-form-item>
          </el-col>

          <el-col :span="3">
            <el-form-item label="是否过滤" :label-width="92">
              <el-select v-model="q.filter_outliers" style="width:100%">
                <el-option label="否" :value="false"/>
                <el-option label="是" :value="true"/>
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="6">
            <el-form-item label="开始日期" required>
              <el-date-picker v-model="q.start_date" type="date" :disabled-date="disableAfterEnd" placeholder="开始 ≤ 31天" style="width:100%"/>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="结束日期" required>
              <el-date-picker v-model="q.end_date" type="date" :disabled-date="disableBeforeStart" placeholder="结束 ≤ 31天" style="width:100%"/>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="16" style="margin-top: 4px;">
          <el-col :span="5">
            <el-form-item label="因子数量" required>
              <el-select v-model="factorCount" style="width:100%">
                <el-option v-for="n in [1,2,3]" :key="n" :label="String(n)" :value="n" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 动态：因子 1..3，每个因子 = 工站 + 参数类型 -->
        <el-row v-for="(fx, idx) in factorList" :key="idx" :gutter="16" style="margin-top: 4px;">
          <el-col :span="5">
            <el-form-item :label="`工站 ${idx+1}`" required>
              <el-select v-model="fx.station" placeholder="选择工站" @change="() => fetchParams(idx)" style="width:100%">
                <el-option v-for="s in stationOpts" :key="s" :label="s" :value="s"/>
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="5">
            <el-form-item :label="`参数类型 ${idx+1}`" required>
              <el-select v-model="fx.parameter_type" placeholder="按工站联动" style="width:100%">
                <el-option v-for="p in paramOpts[idx]" :key="p" :label="p" :value="p"/>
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

    <!-- ============ 结果模块：直方图 ============ -->
    <el-card class="result-card" shadow="never">
      <template #header><div class="card-title">图表分析</div></template>

      <div class="chart-box" v-loading="loading">
        <v-chart v-if="chartOption" :option="chartOption" autoresize class="chart-echarts" />
        <el-empty v-else description="暂无图表" />
      </div>
    </el-card>

    <!-- ============ 结果模块：因子统计（均值/标准差/CPK/散点数） ============ -->
    <el-card class="result-card" shadow="never">
      <template #header><div class="card-title">因子统计</div></template>
      <el-table :data="factorStats" border size="small" stripe>
        <el-table-column prop="name" label="因子" min-width="220" />
        <el-table-column prop="mean" label="均值" width="120" />
        <el-table-column prop="std" label="标准差" width="120" />
        <el-table-column prop="cpk" label="CPK" width="120" />
        <el-table-column prop="n" label="散点数" width="120"/>
      </el-table>
    </el-card>

    <!-- ============ 结果模块：明细数据（分页/可导出） ============ -->
    <el-card class="table-card" shadow="never">
      <template #header><div class="card-title">明细数据</div></template>
      <el-table :data="pagedData" border size="small" style="width:100%" v-loading="loading">
        <el-table-column prop="row_no"    label="序号" width="70" fixed="left"/>
        <el-table-column prop="PART_NO"   label="物料号" width="120"/>
        <el-table-column prop="SN"        label="SN" width="160"/>
        <el-table-column prop="WorkOrder" label="工单号" width="120"/>
        <el-table-column prop="Station"   label="工站" width="120"/>
        <el-table-column prop="Operator"  label="人员" width="80"/>

        <!-- Wafer 行转列：固定六列 -->
        <el-table-column prop="TIA"   label="TIA" width="90"/>
        <el-table-column prop="PIC"   label="PIC" width="90"/>
        <el-table-column prop="Laser" label="Laser" width="100"/>
        <el-table-column prop="PD"    label="PD" width="90"/>
        <el-table-column prop="PCBA"  label="PCBA" width="100"/>
        <el-table-column prop="DSP"   label="DSP" width="90"/>

        <!-- 其它常规字段 -->
        <el-table-column prop="Temp"     label="温度" width="90"/>
        <el-table-column prop="CH"       label="通道" width="90"/>
        <el-table-column
          v-for="p in tableParamCols"
          :key="'param-'+p"
          :prop="p"
          :label="p"
          width="140"
        />
        <el-table-column prop="EndTime"  label="测试时间" width="180"/>
      </el-table>

      <div class="pager-bar">
        <div class="left">
          <span class="muted">共 {{ tableData.length }} 条</span>
        </div>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          background
          :page-sizes="[20, 50, 100, 200]"
          layout="total, sizes, prev, pager, next, jumper"
          :total="tableData.length"
          @size-change="onSizeChange"
          @current-change="onPageChange"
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
import { BarChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, TitleComponent, DataZoomComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import VChart from 'vue-echarts'

use([BarChart, GridComponent, TooltipComponent, LegendComponent, TitleComponent, DataZoomComponent, CanvasRenderer])

/* ===================== 基础数据 ===================== */
const SITE_OPTIONS = [
  { label:'苏州', value:'苏州' }, { label:'泰国', value:'泰国' },
  { label:'铜陵', value:'铜陵' }, { label:'台湾', value:'台湾' },
]

const q = ref({
  sites: SITE_OPTIONS.map(s => s.value),
  part_no: '',
  filter_outliers: false,
  start_date: '',
  end_date: '',
})

const factorCount = ref<number>(1)
// 因子：[{ station, parameter_type }]
const factorList = ref<Array<{station:string, parameter_type:string}>>([
  { station:'', parameter_type:'' }
])

const stationOpts = ref<string[]>([])
const paramOpts   = ref<string[][]>([[]]) // 每个因子的参数类型列表

const chartOption = ref<any | null>(null)
const factorStats = ref<Array<{name:string; mean:any; std:any; cpk:any; n:number}>>([])

const tableData = ref<any[]>([])
const tableParamCols = ref<string[]>([])
const loading   = ref(false)
const materialError = ref('')

/* ===================== 工具 & 约束 ===================== */
function fmt(d: string | number | Date | null): string {
  if (!d) return ''
  const t = new Date(d)
  const p = (n:number)=>String(n).padStart(2,'0')
  return `${t.getFullYear()}-${p(t.getMonth()+1)}-${p(t.getDate())} 00:00:00`
}
function daysDiff(a:any,b:any){ return Math.abs((+new Date(a)-+new Date(b))/86400000) }
function disableAfterEnd(d:Date){ if(!q.value.end_date) return false; return d>new Date(q.value.end_date) }
function disableBeforeStart(d:Date){ if(!q.value.start_date) return false; return d<new Date(q.value.start_date) }
function validPartNo(v:string){
  if(!v){ materialError.value=''; return true }
  const ok = /^(260|262|280).*/.test(v)
  materialError.value = ok ? '' : '仅支持 260/262/280 开头'
  return ok
}

/* ===================== 动态因子数量 ===================== */
watch(factorCount, (n)=>{
  const old = factorList.value
  // 扩容
  while (factorList.value.length < n) {
    factorList.value.push({ station:'', parameter_type:'' })
    paramOpts.value.push([])
  }
  // 缩容
  while (factorList.value.length > n) {
    factorList.value.pop()
    paramOpts.value.pop()
  }
})

/* ===================== 联动：物料/时间/厂区变化 → 刷新工站 ===================== */
watch([()=>q.value.part_no, ()=>q.value.start_date, ()=>q.value.end_date, ()=>q.value.sites], async ()=>{
  if(!validPartNo(q.value.part_no) || !q.value.start_date || !q.value.end_date) return
  await fetchStations()
})

async function fetchStations(){
  const { data } = await axios.post('/analysis/type1/meta/stations', {
    part_no: q.value.part_no,
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    sites: q.value.sites
  })
  stationOpts.value = data || []
  // 清空已选
  factorList.value.forEach((f,idx)=>{ f.station=''; f.parameter_type=''; paramOpts.value[idx]=[] })
}

async function fetchParams(idx:number){
  const fx = factorList.value[idx]
  if(!fx.station){ paramOpts.value[idx]=[]; fx.parameter_type=''; return }
  const { data } = await axios.post('/analysis/type1/meta/params-by-station', {
    station: fx.station,
    part_no: q.value.part_no,
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    sites: q.value.sites
  })
  paramOpts.value[idx] = data || []
  fx.parameter_type = ''
}

/* ===================== 查询 & 渲染 ===================== */
async function onSearch(){
  // 校验
  if(!q.value.start_date || !q.value.end_date || !validPartNo(q.value.part_no)){
    ElMessage.warning('请完整填写：时间与物料（260/262/280 开头）'); return
  }
  if(daysDiff(q.value.start_date, q.value.end_date) > 31){
    ElMessage.warning('时间范围不得超过 31 天'); return
  }
  if(factorList.value.some(f => !f.station || !f.parameter_type)){
    ElMessage.warning('请为每个因子选择【工站 + 参数类型】'); return
  }

  const payload = {
    start_date: fmt(q.value.start_date),
    end_date: fmt(q.value.end_date),
    part_no: q.value.part_no,
    sites: q.value.sites,
    filter_outliers: q.value.filter_outliers,
    factors: factorList.value.map(f => ({ station: f.station, parameter_type: f.parameter_type })),
  }

  loading.value = true
  try{
    // 1) 直方图数据
    const [histResp, tableResp] = await Promise.all([
      axios.post('/analysis/type3/histogram-data', payload),
      axios.post('/analysis/type3/table', payload),
    ])

    // 直方图：{ bin_labels:[], series:[{name, counts[], mean,std,cpk,n}] }
    const hd = histResp.data || {}
    const labels: string[] = Array.isArray(hd.bin_labels) ? hd.bin_labels.map(String) : []
    const seriesSrc: Array<{name:string; counts:number[]; mean:any; std:any; cpk:any; n:number}> =
      Array.isArray(hd.series) ? hd.series : []

    // 因子统计
    factorStats.value = seriesSrc.map(s => ({
      name: s.name, mean: s.mean, std: s.std, cpk: s.cpk, n: s.n
    }))

    if(labels.length === 0 || seriesSrc.length === 0){
      chartOption.value = null
    }else{
      // ECharts 多系列柱状：半透明叠加 + dataZoom
      chartOption.value = {
        title: { text: '多因子直方图（频数）', left: 'left' },
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'shadow' }
        },
        legend: { top: 8 },
        grid: { left: 48, right: 20, top: 48, bottom: 80 },
        xAxis: { type: 'category', data: labels, axisLabel: { rotate: 28 } },
        yAxis: { type: 'value', name: '频数' },
        dataZoom: [
          { type: 'slider', height: 22, bottom: 40 },
          { type: 'inside' }
        ],
        series: seriesSrc.map((s,i)=>({
          name: s.name,
          type: 'bar',
          data: s.counts,
          barGap: '-10%',
          // 轻微透明，利于叠加对比；颜色由主题/调色板决定
          itemStyle: { opacity: 0.8 }
        }))
      }
    }

    // 2) 明细表
    // 后端与 type2 保持一致：可直接返回 rows（已做 Wafer 类型行转列）/或 {rows, param_cols}
    const tr = tableResp.data || {}
    tableData.value      = Array.isArray(tr.rows) ? tr.rows : []
    tableParamCols.value = Array.isArray(tr.param_cols) ? tr.param_cols : []
    currentPage.value = 1

    ElMessage.success(`查询成功：表格 ${tableData.value.length} 条`)
  }catch(err:any){
    console.error(err)
    ElMessage.error(err?.response?.data?.detail || '查询失败')
    chartOption.value = null
  }finally{
    loading.value = false
  }
}

/* ===================== 重置 & 导出 ===================== */
function onReset(){
  q.value = {
    sites: SITE_OPTIONS.map(s => s.value),
    part_no: '',
    filter_outliers: false,
    start_date: '',
    end_date: '',
  }
  factorCount.value = 1
  factorList.value = [{ station:'', parameter_type:'' }]
  stationOpts.value = []
  paramOpts.value   = [[]]
  tableData.value = []
  factorStats.value = []
  chartOption.value = null
  materialError.value = ''
}

function exportExcel() {
  if (!tableData.value?.length) { ElMessage.info('暂无数据可导出'); return }
  const headersFixed = [
    'row_no','PART_NO','SN','WorkOrder','Station','Operator',
  ]
  const headersParams = tableParamCols.value           // 动态参数列
  const headersWafer  = ['TIA','PIC','Laser','PD','PCBA','DSP']
  const headersTail   = ['Temp','CH','EndTime']

  const headers = [...headersFixed, ...headersParams, ...headersWafer, ...headersTail]
  const ws = XLSX.utils.json_to_sheet(tableData.value, { header: headers })
  ws['A1'].v = '序号'
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'Sheet1')
  XLSX.writeFile(wb, `分析结果_${Date.now()}.xlsx`)
}

/* ===================== 分页 ===================== */
const currentPage = ref(1)
const pageSize    = ref(50)
const pagedData = computed(()=>{
  const start = (currentPage.value - 1) * pageSize.value
  return tableData.value.slice(start, start + pageSize.value)
})
function onSizeChange(){ currentPage.value = 1 }
function onPageChange(){ /* no-op */ }
</script>

<style scoped>
.page-wrap { padding: 12px 16px 24px; }
.card-title { font-weight: 600; color: #2b2f3a; }
.query-card { margin-bottom: 16px; }
.query-form { position: relative; min-height: 140px; }
.query-actions { display:flex; justify-content:flex-end; gap:10px; margin-top: 6px; }
.result-card, .table-card { margin-top: 12px; }
.chart-box { min-height: 420px; display:flex; align-items:center; justify-content:center; }
.chart-echarts{ width:100%; height:420px; }
.pager-bar{
  display:flex; justify-content:space-between; align-items:center; padding: 8px 0 2px;
}
.muted{ color:#888; font-size:12px; }
</style>

<!-- 全局浅灰背景 & 卡片阴影：与现有风格保持一致 -->
<style>
:root{ --el-bg-color-page:#f5f7fa; }
body{ background:var(--el-bg-color-page); }
.el-card{
  border-radius: 10px;
  border: 1px solid #e9ecef;
  box-shadow: 0 6px 18px rgba(0,0,0,0.06);
}
.el-card__header{
  background:#fff;
  border-bottom-color:#eff2f5;
  font-weight:600;
}
</style>
