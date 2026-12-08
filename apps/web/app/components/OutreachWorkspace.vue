<script setup lang="ts">
type Row = Record<string, any>;
const props = defineProps<{ request: (path: string, options?: Row) => Promise<any> }>();
const tab = ref('contacts'), busy = ref(false), error = ref(''), notice = ref('');
const status = ref<Row>({}), sender = ref<Row>({}), campaigns = ref<Row[]>([]);
const emailsDashboard = ref<{ refresh: () => Promise<void> } | null>(null);
const detailDialog = ref<HTMLDialogElement | null>(null);
const mailboxDisconnected = computed(() => status.value.mailbox_disconnected === true || sender.value.mailbox_disconnected === true);
// This release is review-only. A future server change cannot activate controls here.
const deliveryEnabled = computed(() => false);
const deliveryLockMessage = computed(() => mailboxDisconnected.value ? 'Mailbox disconnected — Sending disabled'
  : typeof status.value.outbound_delivery_enabled !== 'boolean' ? 'Delivery status unavailable — Sending disabled' : 'Sending disabled by the server');
const contactDetail = ref<Row | null>(null), campaignDetail = ref<Row | null>(null);
const stateAt = ref<string | null>(null);
const senderAdmin = ref(false);
const preview = ref<Row | null>(null), reviewed = ref(false), draftDirty = ref(false);
const draft = reactive({ name: '', contact_ids: [] as string[], test_only: true, templates: Array.from({ length: 3 }, () => ({ subject: '', text: '' })) });
const review = reactive({ address_id: '', status: 'reviewed', reference: '', notes: '', collected: '' });
const permission = reactive({ basis: 'unknown', reference: '', notes: '' });
const roleCheck = reactive({ reference: '', notes: '', role_checked_at: new Date().toISOString().slice(0, 10), status: 'current' });
const importedHistory = reactive({ sent_count: 0, reference: '', notes: '' });
const suppliedAddress = reactive({ email: '', origin: 'user_provided', kind: 'individual_business', reference: '' });
const reconciliation = reactive({ message_id: '', outcome: '', reference: '', notes: '' });
const feedbackReview = reactive({ event_id: '', reference: '', notes: '' });
const blockReason = ref('');
const removalReason = ref(''), blacklistAddress = ref('');
const officeHours = reactive({ weekdays: [1, 2, 3, 4, 5], start: '09:00', end: '17:00', timezone: 'Europe/Berlin' });
const weekdays = [[1, 'Monday'], [2, 'Tuesday'], [3, 'Wednesday'], [4, 'Thursday'], [5, 'Friday'], [6, 'Saturday'], [7, 'Sunday']] as const;
const senderForm = reactive<Row>({
  transport: 'smtp', from_email: '', username: '', smtp_host: '', smtp_port: 587,
  smtp_security: 'starttls', smtp_auth_mode: 'password', imap_host: '', imap_port: 993,
  imap_security: 'tls', imap_auth_mode: 'password', imap_folder: '', tenant_id: '', client_id: '',
  feedback_folder_id: '', unsubscribe_base_url: '', followup_days: 7, daily_limit: 20,
  alias_authorization: '', public_endpoint_verified: false, dkim_headers_verified: false, enable_one_click: false,
});
const asRows = (value: unknown): Row[] => Array.isArray(value) ? value.filter((row) => row && typeof row === 'object') : [];
const items = (value: any): Row[] => asRows(Array.isArray(value) ? value : value?.items);
const display = (value: any) => value == null || value === '' ? 'Unknown' : typeof value === 'object' ? JSON.stringify(value) : String(value).replaceAll('_', ' ');
const when = (value: any) => value ? new Date(value).toLocaleString('de-DE') : '—';
const name = (contact: Row) => contact.display_name || contact.person || contact.name || 'Unnamed contact';
const company = (contact: Row) => contact.company_name || contact.company || 'Unknown company';
const blocked = (contact: Row) => !!(contact.do_not_contact ?? contact.dnc);
const reasons = (contact: Row) => Array.isArray(contact.eligibility?.reasons) ? contact.eligibility.reasons : [];
const reasonText = (value: any) => typeof value === 'string' ? value : value?.message || value?.reason || value?.code || display(value);
const generateLabel = (contact: Row) => contact.generate === true ? 'true' : contact.generate === false ? 'false' : '—';
const generateMeaning = (contact: Row) => contact.generate === true ? 'Generated naming-pattern suggestion; not directly published for this person.'
  : contact.generate === false ? 'Directly published with person association; not a deliverability or sending-permission claim.'
    : 'Publication or generation provenance is unknown, user-provided, unresolved, or no email exists.';
const safeLink = (value: unknown) => {
  if (typeof value !== 'string' || /[\s<>]/.test(value)) return false;
  try { const url = new URL(value); return ['http:', 'https:'].includes(url.protocol) && !!url.hostname && !url.username && !url.password; } catch { return false; }
};
const sourceFields = (contact: Row) => [
  ['email_source_url', 'Email source'], ['role_source_url', 'Role source'], ['person_source_url', 'Person source'],
].map(([field, label]) => ({ label, url: contact[field!] || contact[field!.replace('_url', '')] || (field === 'email_source_url' ? contact.source_url : null) })).filter((source) => safeLink(source.url));
const currentContact = computed<Row>(() => contactDetail.value?.contact || {});
const retainedAddress = (address: Row) => ({ ...address, generate: address.kind !== 'individual_business' ? null
  : address.individual_association === true && address.origin === 'published' ? false
    : address.id === currentContact.value.address_id ? currentContact.value.generate : address.origin === 'generated_pattern' ? true : null });
const addresses = computed(() => asRows(contactDetail.value?.addresses || currentContact.value.addresses));
const pattern = computed<Row>(() => contactDetail.value?.pattern || {});
const patterns = computed(() => asRows(pattern.value.patterns));
const campaign = computed<Row>(() => campaignDetail.value?.campaign || campaignDetail.value || {});
const previewItems = computed(() => asRows(preview.value?.items));
const eligiblePreview = computed(() => previewItems.value.filter((item) => item.eligible));
const campaignMessages = computed(() => asRows(campaignDetail.value?.messages || campaignDetail.value?.history));
const contactHistory = computed(() => asRows(contactDetail.value?.history || currentContact.value.history));
const canReviewInvalidFeedback = (event: Row) => event.kind === 'ambiguous_feedback' && !!event.message_id
  && ['5.1.1', '5.1.3', '5.1.6'].includes(event.data?.status);
const eventLabel = (event: Row) => event.kind === 'human_reply' && event.message_id ? 'Human reply received'
  : event.kind === 'human_reply' && event.data?.reason && Object.hasOwn(event.data, 'cancelled_pending') ? 'Follow-ups stopped after reply'
    : display(event.event_type || event.type || event.kind);
const state = (value: any) => typeof value === 'object' ? value?.status || value?.state || value?.message || 'Unknown' : value || 'Not connected';
const setupSteps = computed(() => Array.isArray(sender.value.setup_required) ? sender.value.setup_required : sender.value.setup_required
  ? [`Configure the mailbox provider and encrypted local credentials${sender.value.secret_directory ? ' in ' + sender.value.secret_directory : ''}. See the administrator setup guide.`] : []);
let statusPoll: ReturnType<typeof setInterval> | undefined;
let statusSerial = 0;
let contactViewSerial = 0;

async function act(work: () => Promise<any>, message = '') {
  if (busy.value) return;
  busy.value = true; error.value = ''; notice.value = '';
  try { await work(); if (message) notice.value = message; } catch (caught: any) { error.value = caught.message || 'The action could not be completed.'; }
  finally { busy.value = false; }
}
async function loadContacts() {
  await emailsDashboard.value?.refresh();
}
async function loadStatus() {
  const serial = ++statusSerial;
  try { const value = await props.request('/outreach/status'); if (serial === statusSerial) status.value = value; }
  catch (caught) { if (serial === statusSerial) status.value = { ...status.value, outbound_delivery_enabled: false }; throw caught; }
}
async function loadSender() {
  try { sender.value = await props.request('/outreach/sender'); senderAdmin.value = true; }
  catch (caught: any) {
    if (caught.status === 403) { sender.value = { restricted: true }; senderAdmin.value = false; return; }
    throw caught;
  }
  const config = sender.value.config || {};
  Object.keys(senderForm).forEach((key) => { if (config[key] != null) senderForm[key] = config[key]; });
  senderForm.transport = config.transport === 'graph' ? 'microsoft_graph' : config.transport || 'smtp';
  senderForm.client_id = config.client_id || config.oauth_client_id || '';
  senderForm.tenant_id = config.tenant_id || config.oauth_tenant || '';
  senderForm.feedback_folder_id = config.feedback_folder_id || config.graph_folder_id || config.graph_feedback_folder_id || '';
}
async function loadOfficeHours() {
  const value = await props.request('/outreach/office-hours');
  const config = value.office_hours || value;
  officeHours.weekdays = Array.isArray(config.weekdays) ? [...config.weekdays] : [1, 2, 3, 4, 5];
  officeHours.start = config.start || '09:00'; officeHours.end = config.end || '17:00'; officeHours.timezone = config.timezone || 'Europe/Berlin';
}
async function saveOfficeHours() {
  if (!requireAdmin()) return;
  await act(async () => { await props.request('/outreach/office-hours', { method: 'POST', body: {
    weekdays: [...officeHours.weekdays].sort(), start: officeHours.start, end: officeHours.end, timezone: officeHours.timezone,
  } }); }, 'Future office hours saved. Mailbox access, manual sending and automatic delivery remain disabled.');
}
async function loadCampaigns() { campaigns.value = items(await props.request('/outreach/campaigns')); }
async function refresh() {
  const contactId = currentContact.value.id, campaignId = campaign.value.id;
  const contactSerial = contactViewSerial;
  await Promise.all([loadStatus(), loadSender(), loadContacts(), loadCampaigns(), loadOfficeHours()]);
  if (contactId) await reloadContact(contactId, contactSerial);
  if (campaignId) campaignDetail.value = await props.request(`/outreach/campaigns/${campaignId}`);
}
watch(contactDetail, async (value) => {
  if (!value) return;
  await nextTick(); if (detailDialog.value && !detailDialog.value.open) detailDialog.value.showModal();
});
onMounted(() => {
  act(refresh);
  statusPoll = setInterval(() => { if (!busy.value) loadStatus().catch(() => {}); }, 5000);
});
onUnmounted(() => { clearInterval(statusPoll); statusSerial++; contactViewSerial++; });
function requireAdmin() { if (senderAdmin.value) return true; error.value = 'Outreach changes require a configured administrator.'; return false; }
function requireDelivery() { if (deliveryEnabled.value) return true; error.value = deliveryLockMessage.value; return false; }
async function syncContacts() { if (!requireAdmin()) return; await act(async () => { await props.request('/outreach/contacts/sync', { method: 'POST', body: {} }); await Promise.all([loadContacts(), loadStatus()]); }, 'Saved research contacts synced. No websites were crawled.'); }
async function openContact(contact: Row) {
  if (busy.value) return;
  const serial = ++contactViewSerial;
  contactDetail.value = null;
  await act(async () => {
    const query = contact.address_id ? '?address_id=' + encodeURIComponent(contact.address_id) : '';
    const detail = await props.request(`/outreach/contacts/${contact.id}${query}`);
    if (serial !== contactViewSerial) return;
    contactDetail.value = detail;
    review.address_id = contact.address_id || addresses.value.find((address) => address.preferred)?.id || addresses.value[0]?.id || '';
    blacklistAddress.value = review.address_id; removalReason.value = '';
    review.status = 'reviewed'; review.reference = ''; review.notes = ''; review.collected = '';
    permission.basis = currentContact.value.permission_basis?.basis || currentContact.value.permission_basis || 'unknown'; permission.reference = ''; permission.notes = '';
    roleCheck.reference = ''; roleCheck.notes = ''; roleCheck.status = 'current';
    importedHistory.sent_count = Number(currentContact.value.sent_count || 0); importedHistory.reference = ''; importedHistory.notes = ''; blockReason.value = '';
    suppliedAddress.email = ''; suppliedAddress.origin = 'user_provided'; suppliedAddress.reference = '';
    feedbackReview.event_id = ''; feedbackReview.reference = ''; feedbackReview.notes = '';
  });
}
function closeContact() { contactViewSerial++; contactDetail.value = null; }
async function reloadContact(id: string, serial = contactViewSerial) {
  if (serial !== contactViewSerial || currentContact.value.id !== id) return;
  const detail = await props.request(`/outreach/contacts/${id}`);
  if (serial === contactViewSerial && currentContact.value.id === id) contactDetail.value = detail;
}
async function manageContactBlacklist(scope: 'contact' | 'company' | 'email', remove = false) {
  if (!requireAdmin()) return;
  if (!remove && blockReason.value.trim().length < 3) { error.value = 'Record a blacklist reason of at least three characters.'; return; }
  const contact = currentContact.value;
  const serial = contactViewSerial;
  if (scope === 'company' && !contact.company_id) { error.value = 'A known legal company is required. Nothing was changed.'; return; }
  if (scope === 'email' && !addresses.value.some((address) => address.id === blacklistAddress.value)) { error.value = 'Select a recorded email address. Nothing was changed.'; return; }
  await act(async () => {
    await props.request('/outreach/blacklist' + (remove ? '/remove' : ''), { method: 'POST', body: {
      contact_ids: scope === 'contact' ? [contact.id] : [], company_ids: scope === 'company' ? [contact.company_id] : [],
      address_ids: scope === 'email' ? [blacklistAddress.value] : [], reason: remove ? removalReason.value.trim() : blockReason.value.trim(),
    } });
    await reloadContact(contact.id, serial);
    await loadContacts();
  }, remove ? 'Manual blacklist removed for this scope. Unsubscribes, other restrictions and counts remain unchanged.' : 'Manual blacklist saved for this scope. No message was sent.');
}
async function contactAction(suffix: string, body: Row, message: string) {
  if (!requireAdmin()) return;
  const serial = contactViewSerial;
  await act(async () => {
    const id = currentContact.value.id;
    await props.request(`/outreach/contacts/${id}/${suffix}`, { method: 'POST', body });
    await reloadContact(id, serial);
    await Promise.all([loadContacts(), loadStatus()]);
  }, message);
}
async function confirmInvalidFeedback() {
  if (!requireAdmin() || !feedbackReview.event_id) return;
  const serial = contactViewSerial;
  await act(async () => {
    const contactId = currentContact.value.id;
    const { event_id, ...body } = feedbackReview;
    await props.request(`/outreach/feedback/${event_id}/confirm-invalid`, { method: 'POST', body });
    await reloadContact(contactId, serial);
    feedbackReview.event_id = ''; feedbackReview.reference = ''; feedbackReview.notes = '';
    await Promise.all([loadContacts(), loadStatus()]);
  }, 'Provider-reviewed invalid recipient recorded. Accepted history is retained and future sending is blocked.');
}
function changedDraft() { draftDirty.value = true; preview.value = null; reviewed.value = false; }
function draftSelected(ids: string[]) { draft.contact_ids = ids; newDraft(); }
function newDraft() {
  campaignDetail.value = null; draft.name = ''; draft.test_only = true; draft.templates = Array.from({ length: 3 }, () => ({ subject: '', text: '' }));
  preview.value = null; reviewed.value = false; draftDirty.value = true; tab.value = 'campaigns';
}
async function openCampaign(value: Row) {
  await act(async () => {
    campaignDetail.value = await props.request(`/outreach/campaigns/${value.id}`);
    const data = campaign.value;
    draft.name = data.name || ''; draft.contact_ids = [...(data.contact_ids || [])]; draft.test_only = data.test_only !== false;
    draft.templates = Array.from({ length: 3 }, (_, index) => ({ subject: data.templates?.[index]?.subject || '', text: data.templates?.[index]?.text || '' }));
    draftDirty.value = false; preview.value = null; reviewed.value = false; tab.value = 'campaigns';
  });
}
async function saveDraft() {
  if (!requireAdmin()) return;
  await act(async () => {
    const body = { name: draft.name, templates: draft.templates.filter((template) => template.subject || template.text), contact_ids: draft.contact_ids, test_only: draft.test_only };
    const value = await props.request('/outreach/campaigns' + (campaign.value.id ? '/' + campaign.value.id : ''), { method: campaign.value.id ? 'PATCH' : 'POST', body });
    campaignDetail.value = value; draftDirty.value = false; preview.value = null; reviewed.value = false; await loadCampaigns();
  }, 'Draft saved. No messages were queued.');
}
async function preparePreview() {
  if (!requireAdmin()) return;
  await act(async () => { preview.value = await props.request(`/outreach/campaigns/${campaign.value.id}/preview`, { method: 'POST', body: {} }); reviewed.value = false; });
}
async function enqueue() {
  if (!requireAdmin() || !requireDelivery()) return;
  if (!reviewed.value || !preview.value?.review_token) return;
  await act(async () => {
    const result = await props.request(`/outreach/campaigns/${campaign.value.id}/enqueue`, { method: 'POST', body: { review_token: preview.value!.review_token } });
    campaignDetail.value = await props.request(`/outreach/campaigns/${campaign.value.id}`);
    preview.value = null; reviewed.value = false;
    await Promise.all([loadCampaigns(), loadStatus(), loadContacts()]);
    const queued = Array.isArray(result.queued) ? result.queued.length : 0;
    const excluded = Array.isArray(result.blocked) ? result.blocked.length : 0;
    notice.value = `${queued} messages queued; ${excluded} blocked after the final check. Provider acceptance and inbox delivery are recorded separately.`;
  });
}
async function campaignAction(action: string) {
  if (!requireAdmin() || (action === 'resume' && !requireDelivery())) return;
  await act(async () => {
    await props.request(`/outreach/campaigns/${campaign.value.id}/${action}`, { method: 'POST', body: {} });
    campaignDetail.value = await props.request(`/outreach/campaigns/${campaign.value.id}`); await loadCampaigns();
  });
}
async function reconcileMessage() {
  if (!requireAdmin() || !reconciliation.message_id) return;
  await act(async () => {
    const { message_id, ...body } = reconciliation;
    await props.request(`/outreach/messages/${message_id}/reconcile`, { method: 'POST', body });
    campaignDetail.value = await props.request(`/outreach/campaigns/${campaign.value.id}`);
    reconciliation.message_id = ''; reconciliation.outcome = ''; reconciliation.reference = ''; reconciliation.notes = '';
    await Promise.all([loadCampaigns(), loadStatus(), loadContacts()]);
  }, 'Provider-evidence reconciliation recorded. No retry was submitted automatically.');
}
async function cancelMessage(id: string) {
  if (!requireAdmin()) return;
  await act(async () => {
    await props.request(`/outreach/messages/${id}/cancel`, { method: 'POST', body: {} });
    campaignDetail.value = await props.request(`/outreach/campaigns/${campaign.value.id}`);
    await Promise.all([loadStatus(), loadContacts()]);
  }, 'Pending message cancelled. Its frozen history remains; a replacement requires a new reviewed draft.');
}
async function prepareTest() {
  if (!requireAdmin() || !requireDelivery()) return;
  await act(async () => {
    const result = await props.request('/outreach/test/prepare', { method: 'POST', body: {} });
    const id = result.campaign?.id || result.campaign_id;
    if (!id) throw new Error('The authorized test draft could not be prepared.');
    campaignDetail.value = await props.request(`/outreach/campaigns/${id}`);
    draft.name = campaign.value.name || ''; draft.contact_ids = [...(campaign.value.contact_ids || [])]; draft.test_only = campaign.value.test_only !== false;
    draft.templates = Array.from({ length: 3 }, (_, index) => ({ subject: campaign.value.templates?.[index]?.subject || '', text: campaign.value.templates?.[index]?.text || '' }));
    draftDirty.value = false; preview.value = null; reviewed.value = false; tab.value = 'campaigns';
    await Promise.all([loadContacts(), loadCampaigns()]);
  }, 'Authorized self-test draft prepared. No messages were sent or queued.');
}
async function emergencyStop(enabled: boolean) {
  if (!requireAdmin() || (!enabled && !requireDelivery())) return;
  if (enabled && !window.confirm('Stop outreach submission and pause pending sending now?')) return;
  await act(async () => { await props.request('/outreach/emergency-stop', { method: 'POST', body: { enabled } }); await Promise.all([loadStatus(), loadCampaigns()]); }, enabled ? 'Emergency stop recorded. Already submitted messages cannot be recalled.' : 'Emergency stop cleared. The sender remains paused until explicitly resumed.');
}
async function saveSender() { if (!requireAdmin() || !requireDelivery()) return; await act(async () => { await props.request('/outreach/sender/save', { method: 'POST', body: { config: { ...senderForm } } }); await Promise.all([loadSender(), loadStatus()]); }, 'Sender settings saved. Saving settings does not send a message.'); }
async function testSender(feedback = false) { if (!requireAdmin() || !requireDelivery()) return; await act(async () => { await props.request('/outreach/sender/' + (feedback ? 'feedback-test' : 'test'), { method: 'POST', body: {} }); await Promise.all([loadSender(), loadStatus()]); }, feedback ? 'Feedback connection check completed. Review the recorded status.' : 'Sender connection check completed. No message was sent.'); }
async function senderAction(action: 'pause' | 'resume') { if (!requireAdmin() || (action === 'resume' && !requireDelivery())) return; await act(async () => { await props.request('/outreach/sender/' + action, { method: 'POST', body: {} }); await Promise.all([loadSender(), loadStatus()]); }, action === 'pause' ? 'Sender paused. Already submitted messages cannot be recalled.' : 'Sender resumed after its connection and safety checks.'); }
function safePreviewHtml(value: any) {
  const document = new DOMParser().parseFromString(String(value || ''), 'text/html');
  document.querySelectorAll('script,iframe,object,embed,base,form,meta,link,img,video,audio,source').forEach((node) => node.remove());
  document.querySelectorAll('*').forEach((node) => [...node.attributes].forEach((attribute) => {
    if (/^on/i.test(attribute.name) || /^(?:src|srcset|action|formaction)$/i.test(attribute.name) || (attribute.name === 'href' && !safeLink(attribute.value))) node.removeAttribute(attribute.name);
  }));
  return '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; form-action \'none\'">' + document.documentElement.outerHTML;
}
</script>

<template>
  <div class="outreach-workspace">
    <div class="page-heading">
      <div><div class="eyebrow">CONTACTS, WITH THEIR HISTORY</div><h1>Emails, with their evidence.</h1><p>Published individual addresses first. Suggestions, history and restrictions stay visible.</p></div>
      <button class="secondary" :disabled="busy" @click="act(refresh)">Refresh outreach</button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice" role="status" aria-label="Outreach action result">{{ notice }}</p>
    <div v-if="!deliveryEnabled" class="outreach-delivery-lock" role="status" aria-label="Mailbox delivery status"><strong>{{ deliveryLockMessage }}</strong><p>Drafts, previews and saved research remain available. Reconnection requires a future explicit instruction; this page cannot enable delivery.</p></div>
    <div class="outreach-tabs" role="tablist" aria-label="Outreach workspace">
      <button v-for="value in ['contacts', 'campaigns', 'sender']" :key="value" role="tab" :aria-selected="tab === value" :class="{ active: tab === value }" @click="tab = value">{{ value === 'contacts' ? 'Contacts & evidence' : value === 'campaigns' ? 'Campaigns & history' : 'Sender settings' }}</button>
    </div>

    <section v-show="tab === 'contacts'">
      <div class="email-sync-toolbar"><p>Company and contact totals describe recorded contacts. Research data stays unchanged until an explicit sync.</p><button class="secondary" :disabled="busy || !senderAdmin" @click="syncContacts">Sync saved research contacts</button></div>
      <EmailDashboard ref="emailsDashboard" :request="request" :admin="senderAdmin" @open-contact="openContact" @draft-selected="draftSelected" @snapshot="stateAt = $event" />
    </section>
    <dialog v-if="contactDetail" ref="detailDialog" class="email-detail-dialog" aria-label="Contact details" @cancel.prevent="closeContact">
      <section class="outreach-contact-review" aria-label="Contact review">
        <div class="outreach-toolbar"><div><h2>{{ name(currentContact) }}</h2><p>{{ company(currentContact) }} · {{ currentContact.position || currentContact.title || 'Role unknown' }}</p></div><button class="secondary" @click="closeContact">Close contact review</button></div>
        <p v-if="error" class="error" role="alert">{{ error }}</p><p v-if="notice" class="notice" role="status">{{ notice }}</p>
        <dl class="facts email-decision-role" aria-label="Decision-maker role and profile evidence"><dt>Published position</dt><dd>{{ currentContact.position || 'Unknown' }}</dd><dt>Normalized role</dt><dd>{{ Array.isArray(currentContact.normalized_roles) && currentContact.normalized_roles.length ? currentContact.normalized_roles.map((role: string) => display(role)).join(' · ') : 'Unknown' }}</dd><dt>Role category / priority</dt><dd>{{ display(currentContact.role_category) }} · {{ currentContact.priority || 'Unknown' }}</dd><dt>Business-profile relevance</dt><dd>{{ display(currentContact.business_profile_relevance?.status) }}<template v-if="currentContact.business_profile_relevance?.profiles?.length"> · {{ currentContact.business_profile_relevance.profiles.map((profile: any) => typeof profile === 'string' ? profile : profile.name).join(' · ') }}</template><p v-for="(reason, index) in currentContact.business_profile_relevance?.reasons || []" :key="index" class="field-note">{{ display(reason) }}</p></dd><dt>Role evidence collected</dt><dd>{{ when(currentContact.role_collected) }}</dd></dl>
        <p class="field-note">P1/P2/P3 describe a supported published role. Profile relevance helps rank contacts; it does not establish authority, ownership, mailbox validity or sending permission.</p>
        <div class="email-detail-counts"><dl aria-label="Contact message counts"><dt>Contact production messages</dt><dd>{{ currentContact.production_sent_count ?? 'Unknown' }}</dd><dt>Contact test messages</dt><dd>{{ currentContact.test_sent_count ?? 'Unknown' }}</dd><dt>Combined historical budget count</dt><dd>{{ currentContact.sent_count ?? 'Unknown' }}</dd></dl><dl aria-label="Company message counts"><dt>Company production messages</dt><dd>{{ currentContact.company_production_sent_count ?? 'Unknown' }}</dd><dt>Company test messages</dt><dd>{{ currentContact.company_test_sent_count ?? 'Unknown' }}</dd><dt>Unknown imported company history</dt><dd>{{ currentContact.company_unknown_history_count ?? 'Unknown' }}</dd></dl></div>
        <section class="email-detail-restrictions" aria-label="Contact restrictions"><h3>Current restrictions</h3><p><strong>{{ currentContact.contact_status || (currentContact.unsubscribed ? 'Unsubscribed' : currentContact.blacklisted ? 'Blacklisted' : 'Sending disabled') }}</strong></p><p v-if="currentContact.unsubscribed">Unsubscribed. Manual blacklist removal cannot reverse this opt-out.</p><p v-if="currentContact.reason || currentContact.reason_code">{{ currentContact.reason || currentContact.reason_code }}</p><p v-for="(reason, index) in reasons(currentContact)" :key="index">{{ reasonText(reason) }}</p><p v-if="currentContact.last_error?.diagnostic">{{ currentContact.last_error.diagnostic }}</p><p>Last contact (including test): {{ when(currentContact.last_contact_at) }} · Delivery: {{ display(currentContact.delivery_status) }}</p><div class="decision-maker-sources"><a v-for="source in sourceFields(currentContact)" :key="source.label" :href="source.url" target="_blank" rel="noopener noreferrer">{{ source.label }} ↗</a></div></section>
        <p class="field-note">Current sending state is installation-wide. A new research run, campaign or sender does not reset accepted sends or objections.</p>
        <p class="email-selected-address"><strong>{{ currentContact.email || 'No individual email found' }}</strong> · Generate {{ generateLabel(currentContact) }} · {{ display(currentContact.origin) }}<br /><small>{{ generateMeaning(currentContact) }}</small></p>
        <div class="outreach-addresses"><article v-for="address in addresses" :key="address.id || address.email" class="outreach-address">
          <h3>{{ address.email }}</h3><p>{{ address.kind === 'general_company' ? 'General company mailbox — not an individual contact' : address.kind === 'department' ? 'Department mailbox — not an individual contact' : 'Recorded individual business address' }}</p><p>Generate <strong>{{ generateLabel(retainedAddress(address)) }}</strong> · Current origin {{ display(address.origin) }} · {{ display(address.kind) }}</p><p v-if="address.stored_origin && address.stored_origin !== address.origin" class="field-note">Retained original origin: {{ display(address.stored_origin) }}. The current classification reflects the available person-association evidence.</p><p>{{ address.kind === 'individual_business' ? generateMeaning(retainedAddress(address)) : 'A general or department address is not proof of a personal email association.' }}</p><p>{{ display(address.email_status || address.review_status || address.status) }}</p>
          <p v-if="address.pattern">Pattern: {{ typeof address.pattern === 'string' ? address.pattern : display(address.pattern.pattern) }}</p>
          <div class="decision-maker-sources"><a v-for="source in sourceFields(address)" :key="source.label" :href="source.url" target="_blank" rel="noopener noreferrer">{{ source.label }} ↗</a></div>
          <p v-if="address.collected_at || address.collected" class="muted">Collected {{ when(address.collected_at || address.collected) }}</p>
          <p v-for="(conflict, index) in address.conflicts || []" :key="index" class="outreach-warning">{{ reasonText(conflict) }}</p>
          <details v-if="address.evidence && Object.keys(address.evidence).length"><summary>Retained address evidence</summary><pre>{{ JSON.stringify(address.evidence, null, 2) }}</pre></details>
        </article></div>
        <button class="secondary" :disabled="busy || blocked(currentContact)" @click="contactAction('generate', {}, 'Pattern analysis completed. Suggestions remain unverified and require review.')">Analyse published naming patterns</button>
        <section v-if="Object.keys(pattern).length" class="outreach-pattern" aria-label="Naming-pattern evidence">
          <h3>Naming-pattern evidence</h3><p>{{ display(pattern.status) }} · {{ pattern.supporting_people_count ?? 0 }} distinct supporting people</p>
          <p v-if="pattern.preferred">Preferred address: <strong>{{ pattern.preferred.email }}</strong> · Generate {{ generateLabel(pattern.preferred) }} · {{ generateMeaning(pattern.preferred) }}</p>
          <p v-else>No preferred suggestion established.</p>
          <p v-for="(reason, index) in pattern.reasons || []" :key="index">{{ reasonText(reason) }}</p>
          <article v-for="(observed, index) in patterns" :key="index"><strong>{{ observed.pattern }} @ {{ observed.domain }}</strong><p>{{ observed.supporting_people_count }} distinct people · {{ display(observed.normalizations) }}</p><div class="table-scroll"><table><thead><tr><th>Observed person</th><th>Published example</th><th>Source / date</th></tr></thead><tbody><tr v-for="(example, position) in observed.examples || []" :key="position"><td>{{ example.name }}</td><td>{{ example.email }}</td><td><a v-if="safeLink(example.source_url)" :href="example.source_url" target="_blank" rel="noopener noreferrer">Supporting source ↗</a><small>{{ when(example.collected_at) }}</small></td></tr></tbody></table></div></article>
          <details v-if="pattern.alternatives?.length"><summary>Unselected alternatives — never enrolled automatically</summary><pre>{{ JSON.stringify(pattern.alternatives, null, 2) }}</pre></details>
          <details v-if="pattern.excluded_examples?.length"><summary>Excluded examples and evidence conflicts</summary><pre>{{ JSON.stringify(pattern.excluded_examples, null, 2) }}</pre></details>
        </section>
        <div class="outreach-form-grid">
          <form class="outreach-subform" @submit.prevent="contactAction('addresses', { ...suppliedAddress }, 'Supplied address stored with its own provenance; no publication or generation was assumed.')"><h3>Add a supplied address</h3><label>Supplied email address<input v-model="suppliedAddress.email" type="email" required maxlength="254" /></label><label>Supplied address origin<select v-model="suppliedAddress.origin"><option value="user_provided">User-provided</option><option value="unknown">Unknown history</option></select></label><label>Supplied email kind<select v-model="suppliedAddress.kind"><option value="individual_business">Individual business</option><option value="general_company">General company</option><option value="department">Department</option></select></label><label>Supplied address reference<input v-model="suppliedAddress.reference" required /></label><p class="field-note">Generate stays empty. Adding an address cannot establish permission, reset the person's history or undo suppression.</p><button class="secondary" :disabled="busy || blocked(currentContact)">Add supplied address</button></form>
          <form class="outreach-subform" @submit.prevent="contactAction('review', { ...review }, 'Address review recorded; generation history is preserved.')"><h3>Address attribution review</h3><label>Address<select v-model="review.address_id" required><option value="" disabled>Select address</option><option v-for="address in addresses" :key="address.id" :value="address.id">{{ address.email }}</option></select></label><label>Review result<select v-model="review.status"><option value="reviewed">Attribution reviewed with supporting evidence</option><option value="published">Direct person-email publication found</option><option value="rejected">Reject attribution</option></select></label><label>Attribution evidence reference<input v-model="review.reference" required placeholder="Source URL or document reference" /></label><label v-if="review.status === 'published'">Publication collection date<input v-model="review.collected" type="datetime-local" required /></label><label>Review notes<textarea v-model="review.notes" required rows="3" /></label><p class="field-note">A reviewed suggestion keeps Generate=true. Only direct person-email publication can change its current origin to published.</p><button class="secondary" :disabled="busy">Record address review</button></form>
          <form class="outreach-subform" @submit.prevent="contactAction('permission', { ...permission }, 'Sending-permission basis recorded separately from contact provenance.')"><h3>Sending permission</h3><label>Recorded permission basis<select v-model="permission.basis"><option value="unknown">Unknown — research only</option><option value="express_consent">Prior express consent</option><option value="existing_customer_exception">Documented existing-customer exception</option></select></label><label>Permission evidence reference<input v-model="permission.reference" :required="permission.basis !== 'unknown'" /></label><label>Permission notes<textarea v-model="permission.notes" rows="3" :required="permission.basis !== 'unknown'" /></label><p class="field-note">Published or generated email, an opt-out link and the three-message cap do not establish permission.</p><button class="secondary" :disabled="busy">Record permission basis</button></form>
          <form class="outreach-subform" @submit.prevent="contactAction('role-check', { ...roleCheck }, 'Manual role check recorded. No professional profile was scraped.')"><h3>Manual role check</h3><p v-if="currentContact.role_check">Last recorded: {{ display(currentContact.role_check.status) }} · {{ when(currentContact.role_check.role_checked_at || currentContact.role_check.checked_at) }}<br /><a v-if="safeLink(currentContact.role_check.reference)" :href="currentContact.role_check.reference" target="_blank" rel="noopener noreferrer">Role-check source ↗</a></p><label>Role-check reference<input v-model="roleCheck.reference" required placeholder="Company source or permitted profile reference" /></label><label>Role checked on<input v-model="roleCheck.role_checked_at" type="date" required /></label><label>Role-check outcome<select v-model="roleCheck.status"><option value="current">Current affiliation supported</option><option value="former">Former role</option><option value="uncertain">Uncertain</option></select></label><label>Role-check notes<textarea v-model="roleCheck.notes" rows="3" required /></label><p class="field-note">Record a human check. CompanyScout does not scrape LinkedIn or access other members’ emails.</p><button class="secondary" :disabled="busy">Record manual role check</button></form>
          <form class="outreach-subform" @submit.prevent="contactAction('history/import', { ...importedHistory }, 'Prior sending history recorded without reducing existing counts.')"><h3>Prior sending history</h3><label>Previously accepted sends<input v-model.number="importedHistory.sent_count" type="number" min="0" required /></label><label>History provenance reference<input v-model="importedHistory.reference" required /></label><label>History notes<textarea v-model="importedHistory.notes" rows="3" required /></label><p class="field-note">External sends are unknown until deliberately recorded. An import cannot reduce existing history or lift a block.</p><button class="secondary" :disabled="busy">Import prior count</button></form>
        </div>
        <section class="email-detail-blacklists" aria-label="Manual blacklists"><h3>Manual blacklists</h3><p>Company scope covers every recorded contact of this legal company, including records hidden by the current list. Email scope affects only the selected recorded address. Unsubscribe and failed-recipient restrictions remain separate.</p><div v-for="entry in currentContact.blacklists || []" :key="entry.id" class="email-blacklist-entry"><strong>{{ display(entry.scope) }} · {{ entry.active === false ? 'Removed' : 'Active' }}</strong><p>{{ entry.reason }}</p><small>{{ when(entry.created) }}<template v-if="entry.removed_at"> · Removed {{ when(entry.removed_at) }} · {{ entry.removal_reason }}</template></small></div><p v-if="!currentContact.blacklists?.length" class="muted">No applicable manual blacklist recorded.</p><label>Contact blacklist reason<input v-model="blockReason" /></label><label>Blacklist email address<select v-model="blacklistAddress"><option value="" disabled>Select a recorded address</option><option v-for="address in addresses" :key="address.id" :value="address.id">{{ address.email }}</option></select></label><div class="email-bulk-buttons"><button class="secondary" :disabled="busy || !senderAdmin" @click="manageContactBlacklist('contact')">Blacklist contact</button><button class="secondary" :disabled="busy || !senderAdmin || !currentContact.company_id" @click="manageContactBlacklist('company')">Blacklist company</button><button class="secondary" :disabled="busy || !senderAdmin || !blacklistAddress" @click="manageContactBlacklist('email')">Blacklist email</button></div><label>Blacklist removal reason<input v-model="removalReason" placeholder="Optional explanation for manual removal" /></label><div class="email-bulk-buttons"><button class="text-button" :disabled="busy || !senderAdmin" @click="manageContactBlacklist('contact', true)">Remove contact blacklist</button><button class="text-button" :disabled="busy || !senderAdmin || !currentContact.company_id" @click="manageContactBlacklist('company', true)">Remove company blacklist</button><button class="text-button" :disabled="busy || !senderAdmin || !blacklistAddress" @click="manageContactBlacklist('email', true)">Remove email blacklist</button></div></section>
        <h3>Contact event history</h3><p v-if="!contactHistory.length" class="muted">No events recorded.</p><div v-else class="table-scroll"><table><thead><tr><th>When</th><th>Event</th><th>State / evidence</th></tr></thead><tbody><tr v-for="event in contactHistory" :key="event.id"><td>{{ when(event.created || event.created_at || event.at) }}</td><td>{{ eventLabel(event) }}</td><td>{{ event.message || event.reason || display(event.data || event.details || event.state) }}<button v-if="senderAdmin && canReviewInvalidFeedback(event)" class="text-button" @click="feedbackReview.event_id = event.id; feedbackReview.reference = ''; feedbackReview.notes = ''">Review recipient failure</button></td></tr></tbody></table></div>
        <form v-if="feedbackReview.event_id" class="outreach-subform" aria-label="Provider-reviewed recipient failure" @submit.prevent="confirmInvalidFeedback"><h3>Review a matched recipient failure</h3><p>An untrusted notification alone is insufficient. Confirm only after inspecting authoritative provider evidence that this matched recipient is invalid. This blocks future sending without erasing accepted history.</p><label>Invalid-recipient provider reference<input v-model="feedbackReview.reference" required /></label><label>Invalid-recipient review notes<textarea v-model="feedbackReview.notes" rows="3" required /></label><button class="secondary" :disabled="busy">Confirm invalid recipient (after provider review)</button></form>
      </section>
    </dialog>

    <section v-if="tab === 'campaigns'" aria-label="Campaign drafts and sending history">
      <div class="outreach-toolbar"><p>Drafts and previews never increment sent count. Ordinary follow-ups wait at least {{ sender.config?.followup_days ?? 7 }} days.</p><button class="secondary" :disabled="busy" @click="newDraft">New campaign draft</button></div>
      <div class="outreach-campaign-layout">
        <aside class="card outreach-campaign-list"><h2>Campaigns</h2><button v-for="entry in campaigns" :key="entry.id" :class="{ selected: campaign.id === entry.id }" :disabled="busy" @click="openCampaign(entry)"><strong>{{ entry.name }}</strong><small>{{ display(entry.state) }} · {{ when(entry.created || entry.created_at) }}</small></button><p v-if="!campaigns.length" class="muted">No campaign drafts.</p></aside>
        <section class="card outreach-draft"><h2>{{ campaign.id ? campaign.name : 'Create a reviewed draft' }}</h2><p v-if="campaign.id">State: {{ display(campaign.state) }}</p>
          <form @submit.prevent="saveDraft"><label>Campaign name<input v-model="draft.name" required :disabled="!!campaign.id && campaign.state !== 'draft'" @input="changedDraft" /></label><p>{{ draft.contact_ids.length }} selected contacts. Select recipients in Contacts & evidence; ineligible records stay visible with reasons in the preview.</p><label class="outreach-checkbox"><input v-model="draft.test_only" type="checkbox" :disabled="!status.prospect_sending_enabled || (!!campaign.id && campaign.state !== 'draft')" @change="changedDraft" />Restrict to the authorized self-test pair</label><fieldset :disabled="!!campaign.id && campaign.state !== 'draft'"><div v-for="(template, index) in draft.templates" :key="index" class="outreach-template"><h3>{{ index === 0 ? 'Initial message' : `Follow-up ${index}` }}</h3><label :for="'outreach-subject-' + index">{{ index === 0 ? 'Initial subject' : `Follow-up ${index} subject` }}</label><input :id="'outreach-subject-' + index" v-model="template.subject" :required="index === 0 || !!template.text" @input="changedDraft" /><label :for="'outreach-body-' + index">{{ index === 0 ? 'Initial message text' : `Follow-up ${index} text` }}</label><textarea :id="'outreach-body-' + index" v-model="template.text" rows="5" :required="index === 0 || !!template.subject" @input="changedDraft" /></div></fieldset><p class="field-note">Each message receives its own unsubscribe link. Only the explicit authorized self-test may use compressed timing.</p><button v-if="!campaign.id || campaign.state === 'draft'" class="primary" :disabled="busy || !draft.contact_ids.length">Save campaign draft</button></form>
          <div v-if="campaign.id" class="outreach-toolbar"><button class="secondary" :disabled="busy || draftDirty" @click="preparePreview">Prepare recipient and message preview</button><button class="secondary" disabled @click="campaignAction('pause')">Pause campaign</button><button class="secondary" :disabled="busy || status.emergency_stop || !deliveryEnabled" @click="campaignAction('resume')">Resume campaign</button></div><p v-if="draftDirty && campaign.id" class="field-note">Save changed draft content before preparing a preview.</p>
          <section v-if="preview" class="outreach-message-review" aria-label="Campaign recipient preview"><h3>Frozen message preview</h3><p>{{ eligiblePreview.length }} eligible / {{ previewItems.length }} reviewed items. Eligibility and suppression are rechecked before submission.</p><article v-for="(message, index) in previewItems" :key="message.contact_id + '-' + index" class="outreach-preview-item"><strong>{{ message.email || 'No email' }} · step {{ message.step }}</strong><p :class="{ 'outreach-warning': !message.eligible }">{{ message.eligible ? 'Eligible for this preview' : 'Excluded from sending' }}</p><p v-for="(reason, position) in message.reasons || []" :key="position">{{ reasonText(reason) }}</p><p><strong>{{ message.subject }}</strong></p><pre class="outreach-message-text">{{ message.text }}</pre><details v-if="message.html"><summary>HTML message preview</summary><iframe :srcdoc="safePreviewHtml(message.html)" sandbox="" title="HTML email preview" referrerpolicy="no-referrer" /></details><p v-if="message.next_eligible_at">Next eligible: {{ when(message.next_eligible_at) }}</p><a v-if="safeLink(message.unsubscribe_url)" :href="message.unsubscribe_url" target="_blank" rel="noopener noreferrer">Open confirmation page ↗</a></article><label class="outreach-checkbox"><input v-model="reviewed" type="checkbox" />I reviewed the recipients, content and recorded sending basis.</label><p class="field-note">{{ deliveryEnabled ? 'Queueing may submit these messages through the configured sender. Acceptance is not proof of inbox receipt.' : 'Sending is disabled by the server. This preview cannot be queued.' }}</p><button class="primary" :disabled="busy || !reviewed || !preview.review_token || !eligiblePreview.length || status.emergency_stop || !deliveryEnabled" @click="enqueue">Queue {{ eligiblePreview.length }} reviewed messages for sending</button></section>
          <section v-if="campaign.id" class="outreach-message-review" aria-label="Campaign sending history"><h3>Sending history</h3><p v-if="!campaignMessages.length" class="muted">No submission history recorded for this campaign.</p><div v-else class="table-scroll"><table><thead><tr><th>Message / recipient</th><th>State</th><th>Accepted / delivery</th><th>Diagnostic</th></tr></thead><tbody><tr v-for="message in campaignMessages" :key="message.id"><td>{{ message.email || message.recipient || message.contact_id }}<small>{{ message.message_id || message.id }}</small></td><td>{{ display(message.state) }}<button v-if="message.state === 'unknown_outcome' && senderAdmin" class="text-button" @click="reconciliation.message_id = message.id; reconciliation.outcome = ''; reconciliation.reference = ''; reconciliation.notes = ''">Review submission outcome</button><button v-if="['draft', 'queued', 'deferred'].includes(message.state) && senderAdmin" class="text-button" :disabled="busy" @click="cancelMessage(message.id)">Cancel pending message</button></td><td>{{ when(message.accepted_at) }}<small>Delivery: {{ display(message.delivery_status) }}</small></td><td>{{ message.last_error || message.reason || '—' }}</td></tr></tbody></table></div><form v-if="reconciliation.message_id" class="outreach-subform" @submit.prevent="reconcileMessage"><h3>Reconcile an uncertain submission</h3><p>The budget reservation is held until evidence resolves the submission. A provider lookup or diagnostic is required; no automatic retry follows this action.</p><label>Provider-confirmed submission outcome<select v-model="reconciliation.outcome" required><option value="" disabled>Select the evidenced outcome</option><option value="accepted">Provider accepted this message</option><option value="not_accepted">Provider confirms this message was not accepted</option></select></label><label>Provider evidence reference<input v-model="reconciliation.reference" required /></label><label>Reconciliation notes<textarea v-model="reconciliation.notes" rows="3" required /></label><button class="secondary" :disabled="busy">Record reconciled outcome</button></form></section>
        </section>
      </div>
    </section>

    <section v-if="tab === 'sender' && sender.restricted" class="card" aria-label="Sender settings"><h2>Sender administration</h2><p>Only configured administrators can access mailbox settings or change outreach state. Research contacts and recorded history remain available for review.</p></section>
    <section v-if="tab === 'sender' && !sender.restricted" aria-label="Sender settings" class="email-sender-settings">
      <section class="card" aria-label="Read-only sending configuration"><div class="email-list-heading"><div><h2>Sending configuration</h2><p>Display only. No control on this page can reconnect the mailbox or activate delivery.</p></div><span class="email-status stopped">Locked off</span></div>
        <dl class="email-safety-grid"><div><dt>Mailbox</dt><dd>{{ mailboxDisconnected ? 'Disconnected' : 'Access disabled' }}</dd></div><div><dt>Manual sending</dt><dd>OFF</dd></div><div><dt>Automatic delivery</dt><dd>OFF</dd></div><div><dt>Sender</dt><dd>{{ typeof status.paused !== 'boolean' ? 'Unknown — sending disabled' : status.paused ? 'Paused' : 'Pause not confirmed — sending disabled' }}</dd></div><div><dt>Emergency stop</dt><dd>{{ typeof status.emergency_stop !== 'boolean' ? 'Unknown — sending disabled' : status.emergency_stop ? 'Active' : 'Not confirmed — sending disabled' }}</dd></div><div><dt>Authorized test override</dt><dd>{{ status.test_recipient_override || status.authorized_test?.to || 'bajrams415@gmail.com' }}</dd></div><div><dt>Mailbox access</dt><dd>{{ status.mailbox_access_enabled === true ? 'Server state changed — controls remain locked' : 'OFF' }}</dd></div><div><dt>Outbound delivery</dt><dd>{{ status.outbound_delivery_enabled === true ? 'Server state changed — controls remain locked' : 'OFF' }}</dd></div></dl>
        <p class="field-note">Office hours below are future configuration only. They do not schedule, queue, connect, test or send anything. A future change to delivery requires an explicit instruction.</p>
        <div class="outreach-toolbar"><button class="secondary" disabled>Test connection (no message)</button><button class="secondary" disabled>Check feedback connection</button><button class="secondary" disabled>Pause sender</button><button class="secondary" disabled>Resume sender</button><button class="secondary" disabled>Clear emergency stop</button></div>
        <details class="email-saved-settings"><summary>Saved non-secret mailbox settings</summary><dl class="email-safety-grid"><div><dt>Transport</dt><dd>{{ display(senderForm.transport) }}</dd></div><div><dt>From mailbox</dt><dd>{{ senderForm.from_email || 'Not configured' }}</dd></div><div><dt>Account</dt><dd>{{ senderForm.username || 'Not configured' }}</dd></div><div><dt>Provider host</dt><dd>{{ senderForm.smtp_host || 'Not configured' }}</dd></div><div><dt>Ordinary follow-up interval</dt><dd>{{ senderForm.followup_days }} days</dd></div><div><dt>Daily limit</dt><dd>{{ senderForm.daily_limit }}</dd></div><div><dt>Feedback</dt><dd>{{ mailboxDisconnected ? 'Disconnected' : state(sender.feedback_status) }}</dd></div><div><dt>One-click headers</dt><dd>{{ sender.one_click_enabled ? 'Configured; sending disabled' : 'Disabled' }}</dd></div></dl><p v-for="(limitation, index) in status.limitations || []" :key="index" class="field-note">{{ reasonText(limitation) }}</p><p v-for="(step, index) in setupSteps" :key="index" class="field-note">{{ reasonText(step) }}</p></details>
      </section>
      <form class="card email-office-hours" aria-label="Future office hours" @submit.prevent="saveOfficeHours"><h2>Future office hours</h2><p>Saved for future use; delivery remains disabled.</p><fieldset><legend>Active weekdays</legend><label v-for="[day, label] in weekdays" :key="day" class="email-day"><input v-model="officeHours.weekdays" type="checkbox" :value="day" />{{ label }}</label></fieldset><div class="email-hours-fields"><label>Office hours start<input v-model="officeHours.start" type="time" required /></label><label>Office hours end<input v-model="officeHours.end" type="time" required /></label><label>Timezone<input v-model="officeHours.timezone" required /></label></div><button class="secondary" :disabled="busy || !senderAdmin || !officeHours.weekdays.length">Save future office hours</button></form>
      <section class="card" aria-label="Authorized self-test"><h2>Authorized self-test</h2><p>Recorded test history remains available in Campaigns &amp; history. Test preparation and sending are disabled.</p><p>From: {{ status.authorized_test?.from || senderForm.from_email || 'Not configured' }}<br />To: {{ status.test_recipient_override || status.authorized_test?.to || 'bajrams415@gmail.com' }}</p><button class="secondary" disabled>Prepare authorized self-test (draft only)</button></section>
    </section>
    <p class="outreach-version muted">Operational state: {{ when(status.updated_at || status.as_of || stateAt) }} · version {{ status.outreach_version || 'unknown' }}. Downloaded workbooks are snapshots, not live suppression lists.</p>
  </div>
</template>
