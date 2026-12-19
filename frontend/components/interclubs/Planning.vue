<script setup>
import { ref } from "vue"
import { useI18n } from "vue-i18n"
import { useIdtokenStore } from "@/store/idtoken"
import { useIdbelStore } from "@/store/idbel"
import { storeToRefs } from "pinia"

// communication
defineExpose({ setup })
const tokenstore = useIdtokenStore()
const idbelstore = useIdbelStore()
const { token } = storeToRefs(tokenstore)
const { idbel } = storeToRefs(idbelstore)

const { $backend } = useNuxtApp()
const { t } = useI18n()

//  snackbar and loading widgets
import ProgressLoading from "@/components/ProgressLoading.vue"
import SnackbarMessage from "@/components/SnackbarMessage.vue"
const refsnackbar = ref(null)
let showSnackbar
const refloading = ref(null)
let showLoading

// datamodel
let playersindexed = {}
const players = ref([])
const icseries = ref({})
const icclub = ref({})
const idclub = ref(0)
let round = 0
const icplanning = ref({
  round: 0,
  idclub: 0,
  plannings: [],
})
const pln_status = ref("closed")
let icdata = {}

// validation
const validationdialog = ref(false)
const validationerrors = ref([])

async function calcStatus() {
  // we have the following status
  // - open
  // - closed
  // - noclub
  // - noaccess
  // - expired
  if (!idclub.value) {
    pln_status.value = "noclub"
    players.value = []
    playersindexed = {}
    icseries.value = {}
    return
  }
  let access = await checkAccess()
  if (!access) {
    pln_status.value = "noaccess"
    players.value = []
    playersindexed = {}
    icseries.value = {}
    return
  }
  readICclub()
  const now = new Date()
  const expiry = new Date(icdata.rounds11[round] + "T14:00")
  if (now.valueOf() > expiry.valueOf()) {
    console.log("expired planning")
    pln_status.value = "expired"
    players.value = []
    playersindexed = {}
    icseries.value = {}
    return
  }
  pln_status.value = "open"
  await getICseries()
}

async function checkAccess() {
  if (!token.value || !idclub) return false
  showLoading(true)
  try {
    await $backend("interclub", "interclubadmin", {
      idclub: idclub.value,
      idbel: idbel.value,
      token: token.value,
    })
    return true
  } catch (error) {
    pln_status.value = "noaccess"
    return false
  } finally {
    showLoading(false)
  }
}

function clubLabel(pairingnr, s) {
  let name = ""
  s.teams.forEach((t) => {
    if (t.pairingnumber == pairingnr) {
      name = t.name
      return
    }
  })
  return name
}

async function getICseries() {
  if (!round || (round < 1 && round > 11)) {
    icseries.value = []
    icplanning.value = {}
    readICplanning()
    return
  }
  showLoading(true)
  console.log("getting ICseries")
  try {
    let reply = await $backend("interclub", "clb_getICseries", {
      round: round,
      idclub: idclub.value,
      token: token.value,
    })
    console.log("got icseries")
    icseries.value = reply.data
  } catch (error) {
    console.error(error)
    if (error.code == 401 || error.code == 403) {
      pln_status.value = "noaccess"
      icseries.value = []
      icplanning.value = {}
      readICplanning()
      showSnackbar("Access denied")
      return
    } else {
      showSnackbar("Getting planning data failed")
    }
    return
  } finally {
    showLoading(false)
  }

  icplanning.value = {
    round,
    idclub: idclub.value,
    plannings: [],
  }
  readICplanning()
}

async function readICclub() {
  players.value = []
  playersindexed.value = {}
  icclub.value.players.forEach((p) => {
    if (p.nature != "exported") {
      let player = {}
      let tit = p.titular ? `: ${t("Titular")} ${p.titular}` : ""
      if (p.nature != "exported") {
        player.first_name = p.first_name
        player.last_name = p.last_name
        player.assignedrating = p.assignedrating
        player.idnumber = p.idnumber
        player.titular = p.titular
        player.full = `${p.idnumber}: ${p.last_name}, ${p.first_name} -- ${p.assignedrating} ${tit}`
      }
      players.value.push(player)
      playersindexed[p.idnumber] = player
    }
  })
}

function readICplanning() {
  icseries.value.forEach((s) => {
    // fill in Teams
    s.teams.forEach((t) => {
      let sround = s.rounds[0]
      if (t.idclub == idclub.value) {
        let team = {
          division: t.division,
          games: [],
          index: s.index,
          pairingnumber: t.pairingnumber,
          name: t.name,
          nrgames: icdata.playerperdivision[t.division],
        }
        let avg = 0
        let allassigned = true
        sround.encounters.forEach((enc, encix) => {
          if (enc.icclub_home == idclub.value && enc.pairingnr_home == t.pairingnumber) {
            team.playinghome = true
            team.idclub_opponent = enc.icclub_visit
            team.name_opponent = clubLabel(enc.pairingnr_visit, s)
            team.games = enc.games
          } else if (
            enc.icclub_visit == idclub.value &&
            enc.pairingnr_visit == t.pairingnumber
          ) {
            team.playinghome = false
            team.idclub_opponent = enc.icclub_home
            team.name_opponent = clubLabel(enc.pairingnr_home, s)
            team.games = enc.games
          }
        })
        for (let i = team.games.length; i < team.nrgames; i++) {
          team.games[i] = {
            idnumber_home: null,
            idnumber_visit: null,
            result: "",
          }
        }
        team.games.forEach((g) => {
          if (g.idnumber_home == 0) g.idnumber_home = null
          if (g.idnumber_visit == 0) g.idnumber_visit = null
          if (team.playinghome) {
            if (!g.idnumber_home) {
              allassigned = false
            } else {
              avg += playersindexed[g.idnumber_home].assignedrating
            }
          } else {
            if (!g.idnumber_visit) {
              allassigned = false
            } else {
              avg += playersindexed[g.idnumber_visit].assignedrating
            }
          }
          team.average = allassigned ? avg / team.nrgames : 0
        })
        // do nothing for BYE
        if (team.idclub_opponent) icplanning.value.plannings.push(team)
      }
    })
  })
}

async function savePlanning() {
  let reply
  validationdialog.value = false
  showLoading(true)
  try {
    reply = await $backend("interclub", "clb_saveICplanning", {
      token: token.value,
      icplanning: icplanning.value,
    })
  } catch (error) {
    if (error.code == 401) gotoLogin()
    showSnackbar(t(error.message))
    return
  } finally {
    showLoading(false)
  }
  showSnackbar(t("Planning saved"))
  getICseries()
}

async function setup(icclub_, round_, icdata_) {
  console.log("setup planning")
  showSnackbar = refsnackbar.value.showSnackbar
  showLoading = refloading.value.showLoading
  icclub.value = icclub_
  idclub.value = icclub_.idclub
  icdata = icdata_
  round = parseInt(round_)
  await calcStatus()
}

async function validatePlanning() {
  let reply
  try {
    showLoading(true)
    reply = await $backend("interclub", "clb_validateICplanning", {
      token: token.value,
      icplanning: icplanning.value,
    })
  } catch (error) {
    console.error(error?.message)
    showSnackbar(error.message)
    return
  } finally {
    showLoading(false)
  }
  validationerrors.value = reply.data
  if (validationerrors.value.length) {
    validationerrors.value.forEach((err) => {
      switch (err.errormessage) {
        case "home player order is not correct":
        case "visit player order is not correct":
          err.reason = t("icn.plan_invalidplayerorder")
          break
        case "fide rating too high":
          err.reason = t("icn.plan_ratingtoohigh")
          break
        case "Avg elo too high":
          err.reason = t("icn.plan_avgelohigh")
          break
        case "Titular played in wrong team in the series":
          err.reason = t("icn.plan_titularwrongteam")
          break
        case "reserve already played in other team of series":
          err.reason = t("icn.plan_reservewrongteam")
          break
        default:
          err.reason = err.errmessage
      }
    })
    validationdialog.value = true
  } else {
    savePlanning()
  }
}
</script>
<template>
  <v-container>
    <SnackbarMessage ref="refsnackbar" />
    <ProgressLoading ref="refloading" />
    <v-alert
      type="warning"
      variant="outlined"
      v-if="pln_status == 'closed'"
      :text="t('icn.planning_closed')"
    />
    <v-alert
      type="warning"
      variant="outlined"
      v-if="pln_status == 'noclub'"
      :text="t('icn.select_club')"
    />
    <v-alert
      type="error"
      variant="outlined"
      v-if="pln_status == 'noaccess'"
      :text="t('icn.perm_denied')"
    />
    <v-alert
      type="warning"
      variant="outlined"
      v-if="pln_status == 'expired'"
      :text="t('You can no longer modify the planning of this round')"
    />
    <div v-if="pln_status == 'open'">
      <v-card v-for="(tp, ix) in icplanning.plannings" class="my-2">
        <v-card-title> {{ tp.division }}{{ tp.index }}: {{ tp.name }} </v-card-title>
        <v-card-subtitle class="d-flex">
          <div v-show="tp.playinghome" class="flex-1-1-100">
            {{ icplanning.idclub }} {{ tp.name }} - {{ tp.idclub_opponent }}
            {{ tp.name_opponent }}
          </div>
          <div v-show="!tp.playinghome" class="flex-1-1-100">
            {{ tp.idclub_opponent }} {{ tp.name_opponent }} - {{ tp.idclub }}
            {{ tp.name }}
          </div>
          <div class="flex-0-0">{{ t("Average ELO") }}: {{ tp.average }}</div>
          <VDivider />
        </v-card-subtitle>
        <v-card-text>
          <div v-for="(g, ix) in tp.games">
            <VAutocomplete
              v-model="g.idnumber_home"
              density="compact"
              :items="players"
              item-title="full"
              item-value="idnumber"
              :label="t('Player') + ' ' + (ix + 1)"
              :hide-details="true"
              v-show="tp.playinghome"
              clearable
            />
            <VAutocomplete
              v-model="g.idnumber_visit"
              density="compact"
              :items="players"
              item-title="full"
              item-value="idnumber"
              :label="t('Player') + ' ' + (ix + 1)"
              :hide-details="true"
              v-show="!tp.playinghome"
              clearable
            />
          </div>
        </v-card-text>
      </v-card>
      <div v-show="icseries.length">
        <v-btn @click="validatePlanning()" color="primary">{{ t("Save") }}</v-btn>
      </div>
    </div>

    <VDialog v-model="validationdialog" width="30em">
      <VCard>
        <VCardTitle>
          {{ t("icn.plan_valerror") }}
          <VDivider />
        </VCardTitle>
        <VCardText>
          <div v-for="(err, ix) in validationerrors" :key="ix">
            <p>
              {{ err.division }}{{ err.index }} {{ err.name }}, {{ t("icn.board") }}
              {{ err.boardnr }}: {{ err.reason }}
            </p>
          </div>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn @click="savePlanning">{{ t("Save anyhow") }}</VBtn>
          <VBtn @click="validationdialog = false">{{ t("Cancel") }}</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </v-container>
</template>

<style scoped>
.imported {
  color: purple;
  font-weight: 500;
}

.exported {
  color: rgb(186, 185, 185);
}
</style>
