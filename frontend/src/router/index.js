// src/router/index.js
import { createRouter, createWebHistory } from 'vue-router'

// 懒加载页面
const SingleFactor = () => import('../views/SingleFactor.vue')
const MultiFactor  = () => import('../views/MultiFactor.vue')
const Hist = ()=> import('../views/MultiFactorHistogram.vue')
const MultiFactorScatter = ()=> import('../views/MultiFactorScatter.vue')
const routes = [
  { path: '/', redirect: '/single-factor' }, // 默认跳到单因子
  { path: '/single-factor', component: SingleFactor, meta: { title: '单因子分析' } },
  { path: '/multi-factor',  component: MultiFactor,  meta: { title: '多因子分析' } },
  {
  path: '/multi-hist',
  component: Hist,
  meta: { title: '多因子直方图' }
  },
  { path: '/scatter', component: MultiFactorScatter, meta: { title: '多因子散点图' } }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.afterEach((to) => {
  document.title = to.meta?.title || '分析平台'
})

export default router
