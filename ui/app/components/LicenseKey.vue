<script setup lang="ts">
const { api, act, refresh } = useMontage()
const key = ref(''), busy = ref(false)

const activate = () => act(async () => {
  busy.value = true
  try { await api('/license', { json: { key: key.value } }); key.value = ''; await refresh() } finally { busy.value = false }
})
</script>

<template>
  <form class="flex flex-wrap gap-2.5" @submit.prevent="activate">
    <UInput
      v-model="key" size="lg" class="flex-[1_1_320px]" :ui="{ base: 'font-mono' }" aria-label="License key"
      placeholder="MONTCS-XXXXX-XXXXX-XXXXX-XXXXX" autocomplete="off" spellcheck="false"
    />
    <UButton type="submit" size="lg" color="primary" variant="solid" class="font-semibold text-black" :loading="busy" :disabled="!key.trim()">
      Activate
    </UButton>
  </form>
</template>
