<script setup lang="ts">
const props = defineProps<{ token: string }>();
const loading = ref(true), submitting = ref(false), stopped = ref(false), error = ref('');
const localOnly = ref(false), validLink = ref(false), cancelled = ref(false);
const cancelledTitle = ref<HTMLElement | null>(null);

async function loadLink() {
  loading.value = true;
  error.value = '';
  if (!props.token) {
    error.value = 'This link is incomplete. Use the unsubscribe link in your message.';
    loading.value = false;
    return;
  }
  try {
    const result = await $fetch<Record<string, any>>('/api/outreach/unsubscribe/' + encodeURIComponent(props.token), { credentials: 'omit' });
    validLink.value = true;
    stopped.value = !!result.unsubscribed || !!result.already_unsubscribed || result.status === 'unsubscribed';
    localOnly.value = !!result.local_only || ['localhost', '127.0.0.1', '::1'].includes(window.location.hostname);
  } catch {
    validLink.value = false;
    error.value = 'This unsubscribe link could not be opened. Please retry the link from your message.';
  } finally { loading.value = false; }
}
onMounted(loadLink);

async function cancel() {
  if (submitting.value || stopped.value) return;
  cancelled.value = true;
  error.value = '';
  try { window.close(); } catch { /* Browsers may prevent a directly opened tab from closing itself. */ }
  await nextTick();
  cancelledTitle.value?.focus();
}

async function confirm() {
  if (submitting.value || stopped.value || cancelled.value || !validLink.value || !props.token) return;
  submitting.value = true;
  error.value = '';
  try {
    await $fetch('/api/outreach/unsubscribe/' + encodeURIComponent(props.token), {
      method: 'POST', body: { confirm: true }, credentials: 'omit',
    });
    stopped.value = true;
  } catch {
    error.value = 'We could not record your request. Please try the confirmation again.';
  } finally { submitting.value = false; }
}
</script>

<template>
  <main class="unsubscribe-page">
    <section class="unsubscribe-card" aria-label="Unsubscribe from offers">
      <div class="eyebrow">COMPANYSCOUT</div>
      <p v-if="loading" role="status">Opening your unsubscribe link…</p>
      <template v-else-if="stopped">
        <h1>You’re unsubscribed.</h1>
        <p>Your request applies to future CompanyScout offers from this business, across campaigns and senders.</p>
        <p class="muted">Messages already submitted cannot be recalled. You can close this page.</p>
      </template>
      <template v-else-if="cancelled">
        <h1 ref="cancelledTitle" tabindex="-1">Unsubscribe cancelled.</h1>
        <p role="status">Your preferences have not changed. You can close this tab.</p>
      </template>
      <template v-else>
        <h1>Stop receiving offers from us?</h1>
        <p id="unsubscribe-explanation">Confirm to stop future CompanyScout offers from this business, or cancel to close this page without making changes. No account or explanation is required.</p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <form aria-label="Confirm unsubscribe" aria-describedby="unsubscribe-explanation" @submit.prevent="confirm">
          <div class="unsubscribe-actions">
            <button class="secondary" type="button" :disabled="submitting" @click="cancel">Cancel</button>
            <button v-if="validLink" class="primary" type="submit" :disabled="submitting">{{ submitting ? 'Recording your request…' : 'Confirm' }}</button>
            <button v-else-if="token" class="primary" type="button" :disabled="submitting" @click="loadLink">Retry opening link</button>
          </div>
        </form>
      </template>
      <p v-if="localOnly" class="field-note">This is a local test link. It works only on the computer running CompanyScout.</p>
    </section>
  </main>
</template>
