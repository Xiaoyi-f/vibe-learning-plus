// 路由表 首页与学习页 两条

import { createRouter, createWebHistory } from "vue-router"

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/",
      name: "home",
      component: () => import("@/views/HomeView.vue")
    },
    {
      path: "/t/:slug",
      name: "topic",
      component: () => import("@/views/TopicView.vue")
    },
    {
      path: "/:pathMatch(.*)*",
      redirect: "/"
    }
  ]
})

export default router
