<script setup lang="ts">
// The one gold button of a screen (DESIGN.md, Parts): Export video in the masthead, or a step's own button.
defineProps<{ large?: boolean }>()
</script>

<template>
  <button type="button" class="gold-edge" :class="large ? 'h-11 px-5.5 text-[15px]' : 'h-10 px-5 text-sm'"><slot /></button>
</template>
