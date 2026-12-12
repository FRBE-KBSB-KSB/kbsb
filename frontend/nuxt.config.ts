import vuetify, { transformAssetUrls } from 'vite-plugin-vuetify'

export default defineNuxtConfig({
  app: {
    head: {
      link: [
        {
          rel: 'stylesheet',
          href: '/css/kbsb.css',
        },
      ],
    },
  },

  build: {
    transpile: ['vuetify'],
  },

  css: [
    'vuetify/lib/styles/main.sass',
    '@mdi/font/css/materialdesignicons.min.css',
  ],

  // Only in `yarn dev`, and only when asked for (NUXT_DEVTOOLS=1): a running
  // dev server with devtools was reachable from any web page (the review's
  // SEC-14 RCE). The generated site never includes them.
  devtools: {
    enabled: process.env.NUXT_DEVTOOLS === '1',
    timeline: {
      enabled: true
    }
  },

  experimental: {
    payloadExtraction: false,
  },

  googleSignIn: {
    clientId: '658290412135-ti3t11ovj5q2g10t4mla66r4m8orc2ev.apps.googleusercontent.com',
  },

  modules: [
    '@pinia/nuxt',
    'nuxt-vue3-google-signin',
    async (options, nuxt) => {
      nuxt.hooks.hook('vite:extendConfig',
        config => config.plugins.push(vuetify())
      )
    },
  ],

  nitro: {
    prerender: {
      crawlLinks: true,
      failOnError: false,
      // Not linked from any page the crawler visits, so without this it is
      // never generated and App Engine answers 404 for it.
      routes: ['/tools/tournament_registrations'],
    }
  },

  runtimeConfig: {
    public: {
      apiUrl: process.env.API_URL || 'http://127.0.0.1:8000/',
      // the line below breaks the CORS handling
      // apiUrl: process.env.API_URL || (process.env.NODE_ENV === 'production' ? '/' : 'http://127.0.0.1:8000/'),
      repo_branch: 'master',
    },
  },

  vite: {
    vue: {
      template: {
        transformAssetUrls
      }
    },
    server: {
      watch: {
        usePolling: true
      }
    }
  },

  compatibilityDate: '2024-09-02',
})