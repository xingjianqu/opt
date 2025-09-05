<template>
  <div style="padding: 24px;">
    <!-- 顶部条件输入 -->
    <el-form :inline="true" :model="query" size="small" class="mb-4" @submit.native.prevent>
      <el-form-item label="类别">
        <el-select v-model="query.type" style="width: 100px">
          <el-option label="BY 日期" value="by-date" />
          <!-- 更多选项 -->
        </el-select>
      </el-form-item>
      <el-form-item label="厂区">
        <el-select v-model="query.site" style="width: 100px">
          <el-option label="测试线A" value="A" />
          <el-option label="测试线B" value="B" />
        </el-select>
      </el-form-item>
      <el-form-item label="物料号">
        <el-input v-model="query.materialNo" style="width: 100px"/>
      </el-form-item>
      <el-form-item label="测试项">
        <el-select v-model="query.testItem" style="width: 100px">
          <el-option label="RX AA" value="RX_AA" />
          <el-option label="TX BB" value="TX_BB" />
        </el-select>
      </el-form-item>
      <el-form-item label="时间类型">
        <el-select v-model="query.timeType" style="width: 100px">
          <el-option label="测试时间" value="test_time"/>
        </el-select>
      </el-form-item>
      <el-form-item label="时间">
        <el-date-picker v-model="query.time" type="daterange" range-separator="至" start-placeholder="开始" end-placeholder="结束" style="width: 250px"/>
      </el-form-item>
      <el-form-item label="工单">
        <el-input v-model="query.workOrder" style="width: 120px"/>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" @click="onSearch">查询</el-button>
      </el-form-item>
    </el-form>

    <!-- 上方统计参数区 -->
    <div class="stat-panel mb-4">
      <div>管控上限: {{stats.upLimit}}</div>
      <div>管控下限: {{stats.lowLimit}}</div>
      <div>标准值: {{stats.standard}}</div>
      <div>标准差: {{stats.stdDev}}</div>
      <div>CPK: {{stats.cpk}}</div>
      <div>散点数量: {{stats.count}}</div>
    </div>

    <!-- 图表展示区（ECharts） -->
    <div style="height: 320px; margin-bottom: 24px;">
      <v-chart :option="chartOption" autoresize/>
    </div>

    <!-- 数据表格 -->
    <el-table :data="tableData" border size="small" style="width: 100%;">
      <el-table-column prop="materialNo" label="物料号" width="80"/>
      <el-table-column prop="sn" label="SN" width="140"/>
      <el-table-column prop="station" label="工站" width="100"/>
      <el-table-column prop="workOrder" label="工单号" width="100"/>
      <el-table-column prop="sourceName" label="源流/治具名" width="160"/>
      <el-table-column prop="operator" label="人员" width="60"/>
      <el-table-column prop="fiberNo" label="FiberNo" width="180"/>
      <el-table-column prop="wafer" label="wafer" width="60"/>
      <el-table-column prop="temperature" label="温度" width="60"/>
      <el-table-column prop="channel" label="通道" width="60"/>
      <el-table-column prop="paramType" label="参数类型" width="80"/>
      <el-table-column prop="value" label="测试值" width="100"/>
      <el-table-column prop="testTime" label="测试时间" width="140"/>
    </el-table>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import axios from 'axios'
// 若用 echarts-for-vue
import VChart from 'vue-echarts'

const query = ref({
  type: 'by-date',
  site: '',
  materialNo: '',
  testItem: '',
  timeType: '',
  time: [],
  workOrder: '',
})

const stats = ref({
  upLimit: 1.6,
  lowLimit: 1.3,
  standard: 1.6,
  stdDev: 0.1,
  cpk: 1.15,
  count: 1145
})

const chartOption = ref({
  // 这里用后端返回的 ECharts 配置
  title: { text: '' },
  xAxis: { type: 'category', data: [] },
  yAxis: { type: 'value' },
  series: [{ type: 'boxplot', data: [] }]
})

const tableData = ref([])

const onSearch = async () => {
  // 向后端请求图表与表格数据
  const res = await axios.post('/api/analysis/query', query.value)
  // 假设后端返回：{ stats, chartOption, tableData }
  stats.value = res.data.stats
  chartOption.value = res.data.chartOption
  tableData.value = res.data.tableData
}
</script>

<style scoped>
.mb-4 { margin-bottom: 16px; }
.stat-panel { display: flex; gap: 24px; font-size: 14px; margin-bottom: 12px; }
</style>
