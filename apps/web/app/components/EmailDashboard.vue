<script setup lang="ts">
type Row = Record<string, any>;
const props = defineProps<{ request: (path: string, options?: Row) => Promise<any>; admin: boolean }>();
const emit = defineEmits<{ openContact: [contact: Row]; draftSelected: [ids: string[]]; snapshot: [at: string | null] }>();
const filters = reactive({ view: 'published', q: '', sort: 'company', direction: 'asc', origin: '', kind: '', sent_count: '', eligibility: 'all', reason: '', role_scope: 'all', relevance: 'all' });
const pageSize = ref(25), offset = ref(0), loading = ref(false), mutating = ref(false), error = ref(''), notice = ref('');
const records = ref<Row[]>([]), total = ref(0), metrics = ref<Row>({}), viewCounts = ref<Row>({}), companyRecords = ref<Row[]>([]);
const selectedContacts = ref<string[]>([]), selectedCompanies = ref<string[]>([]), selectionOwners = reactive<Record<string, string | null>>({});
const selectionAddresses = reactive<Record<string, string | null>>({});
const blacklistReason = ref(''), blacklistScope = ref('contact');
const views = [
  ['published', 'Published emails'], ['generated', 'Generated suggestions'], ['missing', 'Missing emails'], ['all', 'All contacts'],
  ['new', 'New contacts'], ['contacted', 'Contacted — no reply'], ['replied', 'Replied'], ['blacklisted', 'Blacklisted'],
  ['unsubscribed', 'Unsubscribed'], ['company_limit', '3+ emails sent'], ['failed', 'Failed / invalid'], ['review', 'Needs review'],
] as const;
const companyMetrics = [
  ['recorded_contact_companies', 'Companies with recorded contacts'], ['companies_with_relevant_decision_makers', 'Companies with relevant decision-makers'], ['companies_with_identified_executives', 'Companies with identified executives'],
  ['companies_without_suitable_individual_emails', 'Companies without suitable individual emails'], ['blacklisted_companies', 'Blacklisted companies'],
] as const;
const decisionMetrics = [
  ['identified_decision_makers', 'Identified decision-makers'], ['decision_makers_p1', 'P1 · Executive leadership'],
  ['decision_makers_p2', 'P2 · Department leadership'], ['decision_makers_p3', 'P3 · Managers / specialists'],
  ['relevant_decision_makers', 'Profile-relevant decision-makers'],
  ['decision_makers_with_published_individual_email', 'Relevant decision-makers · published email'],
  ['decision_makers_with_generated_suggestions', 'Relevant decision-makers · unverified suggestions'],
  ['decision_makers_without_individual_email', 'Relevant decision-makers · missing individual email'],
] as const;
const contactMetrics = [
  ['published_individual_emails', 'Contacts with published individual email'], ['generated_email_suggestions', 'Contacts with generated suggestions'],
  ['new_contacts', 'New contacts · no production outreach'], ['contacted_awaiting_reply', 'Contacted · awaiting reply'],
  ['replied_contacts', 'Replied contacts'], ['unsubscribed_contacts', 'Unsubscribed contacts'],
  ['contacts_at_three_message_limit', 'Contacts at 3 production messages'], ['invalid_email_addresses', 'Invalid email addresses'],
] as const;
const rows = (value: any): Row[] => Array.isArray(value) ? value.filter((item) => item && typeof item === 'object') : [];
const contactName = (contact: Row) => contact.display_name || contact.person || contact.name || 'Unnamed contact';
const companyName = (contact: Row) => contact.company_name || contact.company || 'Unlinked contact';
const knownNumber = (value: any) => typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString('en-GB') : '—';
const date = (value: any) => value ? new Date(value).toLocaleDateString('de-DE') : '—';
const dateTime = (value: any) => value ? new Date(value).toLocaleString('de-DE') : 'No contact date recorded';
const individualEmail = (contact: Row) => contact.kind === 'individual_business' && typeof contact.email === 'string' ? contact.email : null;
const generate = (contact: Row) => contact.generate === true ? 'true' : contact.generate === false ? 'false' : 'unknown';
const normalizedRole = (contact: Row) => typeof contact.normalized_role === 'string' ? contact.normalized_role.replaceAll('_', ' ') : 'Role unresolved';
const roleNames = (contact: Row) => Array.isArray(contact.normalized_roles) ? contact.normalized_roles.join(', ').replaceAll('_', ' ') : normalizedRole(contact);
const relevanceLabels: Record<string, string> = { high: 'Strong profile match', relevant: 'Profile match', global: 'Global leadership', not_relevant: 'Outside profile', unknown: 'Profile unknown' };
const relevanceLabel = (contact: Row) => relevanceLabels[contact.business_profile_relevance?.status] || 'Profile unknown';
const relevanceContext = (contact: Row) => { const relevance = contact.business_profile_relevance || {}; return [...(relevance.profiles || []), ...(relevance.reasons || [])].map((item: any) => typeof item === 'string' ? item : item?.name || '').filter(Boolean).join(' · ') || relevanceLabel(contact); };
const evidenceUrl = (contact: Row) => {
  const value = contact.role_source_url || contact.person_source_url;
  if (typeof value !== 'string') return null;
  try { const url = new URL(value); return ['https:', 'http:'].includes(url.protocol) && !!url.hostname && !url.username && !url.password ? value : null; } catch { return null; }
};
const isPublished = (contact: Row) => contact.published_individual === true && contact.origin === 'published'
  && contact.kind === 'individual_business' && contact.generate === false && !!individualEmail(contact);
const visibleContacts = computed(() => filters.view === 'published' ? records.value.filter(isPublished) : records.value);
const rejectedPublishedRows = computed(() => filters.view === 'published' ? records.value.length - visibleContacts.value.length : 0);
const activeView = computed(() => views.find(([key]) => key === filters.view)?.[1] || 'Contacts');
const metadataByKey = computed(() => new Map(companyRecords.value.map((record) => [record.company_key || record.company_id, record])));
const groups = computed(() => {
  const result: Array<{ key: string; segment: number; info: Row; contacts: Row[] }> = [];
  // Keep the server's requested order, including when sorting by person/date.
  for (const contact of visibleContacts.value) {
    const key = contact.company_key || contact.company_id || 'contact:' + contact.id;
    const previous = result.at(-1);
    if (previous && previous.key === key) previous.contacts.push(contact);
    else result.push({ key, segment: result.length, info: metadataByKey.value.get(key) || {
      company_id: contact.company_id, company: companyName(contact), contact_count: contact.company_contact_count,
      production_sent_count: contact.company_production_sent_count, test_sent_count: contact.company_test_sent_count,
    }, contacts: [contact] });
  }
  return result;
});
const scopedCompanyIds = computed(() => blacklistScope.value === 'company'
  ? [...new Set([...selectedCompanies.value, ...selectedContacts.value.map((id) => selectionOwners[id]).filter((id): id is string => !!id)])]
  : selectedCompanies.value);
const selectedCompanyContactCount = computed(() => scopedCompanyIds.value.reduce((sum, id) => {
  const company = companyRecords.value.find((record) => record.company_id === id);
  return sum + (typeof company?.contact_count === 'number' ? company.contact_count : 0);
}, 0));
const additionalSelectedContacts = computed(() => selectedContacts.value.filter((id) => !scopedCompanyIds.value.includes(selectionOwners[id] || '')).length);
const selectionCount = computed(() => selectedContacts.value.length + selectedCompanies.value.length);
const pageIds = computed(() => visibleContacts.value.map((contact) => contact.id));
const allPageSelected = computed(() => !!pageIds.value.length && pageIds.value.every((id) => selectedContacts.value.includes(id)));
function shortStatus(contact: Row) {
  if (contact.contact_status) return contact.contact_status;
  const codes: Record<string, string> = { sending_disabled: 'Sending disabled', no_email: 'No email', generated: 'Generated — review',
    generated_unverified: 'Generated — review', blacklisted: 'Blacklisted', unsubscribed: 'Unsubscribed', limit_reached: 'Limit reached',
    awaiting_reply: 'Awaiting reply', replied: 'Replied', delivery_failed: 'Delivery failed', invalid_email: 'Delivery failed', needs_review: 'Needs review' };
  return codes[contact.status_code] || (contact.unsubscribed ? 'Unsubscribed' : contact.blacklisted ? 'Blacklisted'
    : contact.generated_suggestion ? 'Generated — review' : !individualEmail(contact) ? 'No email' : 'Sending disabled');
}
function toggleContact(contact: Row) {
  selectionOwners[contact.id] = contact.company_id || null;
  selectionAddresses[contact.id] = contact.address_id || null;
  selectedContacts.value = selectedContacts.value.includes(contact.id) ? selectedContacts.value.filter((id) => id !== contact.id) : [...selectedContacts.value, contact.id];
}
function toggleCompany(id: string) {
  selectedCompanies.value = selectedCompanies.value.includes(id) ? selectedCompanies.value.filter((value) => value !== id) : [...selectedCompanies.value, id];
}
function selectPage() {
  const selected = new Set(selectedContacts.value);
  const remove = allPageSelected.value;
  visibleContacts.value.forEach((contact) => {
    selectionOwners[contact.id] = contact.company_id || null;
    selectionAddresses[contact.id] = contact.address_id || null;
    if (remove) selected.delete(contact.id); else selected.add(contact.id);
  });
  selectedContacts.value = [...selected];
}
function clearSelection() { selectedContacts.value = []; selectedCompanies.value = []; }
let serial = 0, dashboardSerial = 0;
let timer: ReturnType<typeof setTimeout> | undefined;
async function loadContacts() {
  const request = ++serial, requestedView = filters.view;
  loading.value = true;
  const query = new URLSearchParams({ offset: String(offset.value), limit: String(pageSize.value) });
  Object.entries(filters).forEach(([key, value]) => { if (value && value !== 'all') query.set(key, value); });
  // 'all' is a real view; it must never fall back to the strict published default.
  query.set('view', requestedView);
  try {
    const value = await props.request('/outreach/contacts?' + query);
    if (request !== serial || filters.view !== requestedView) return;
    records.value = rows(value.items); total.value = value.total ?? records.value.length;
    if (value.view_counts) viewCounts.value = value.view_counts;
    emit('snapshot', value.outreach_state_at || null);
  } finally { if (request === serial) loading.value = false; }
}
async function loadDashboard() {
  const request = ++dashboardSerial;
  const value = await props.request('/outreach/dashboard');
  if (request !== dashboardSerial) return;
  metrics.value = value.metrics || {};
  companyRecords.value = rows(value.companies);
}
async function refresh() {
  error.value = '';
  try { await Promise.all([loadContacts(), loadDashboard()]); } catch (caught: any) { error.value = caught.message; }
}
async function manageBlacklist(remove = false) {
  if (!props.admin || mutating.value || !selectionCount.value) return;
  if (!remove && blacklistReason.value.trim().length < 3) { error.value = 'Record a blacklist reason of at least three characters.'; return; }
  let contactIds = [...selectedContacts.value], companyIds = [...selectedCompanies.value], addressIds: string[] = [];
  if (blacklistScope.value === 'email') {
    if (companyIds.length || !contactIds.length || contactIds.some((id) => !selectionAddresses[id])) {
      error.value = 'Email scope requires a recorded email for every selected contact and no company selections. Nothing was changed.'; return;
    }
    addressIds = [...new Set(contactIds.map((id) => selectionAddresses[id]!))]; contactIds = [];
  } else if (blacklistScope.value === 'company') {
    if (contactIds.some((id) => !selectionOwners[id])) { error.value = 'Every selected contact must have a known legal company for company scope. Nothing was changed.'; return; }
    companyIds = [...new Set([...companyIds, ...contactIds.map((id) => selectionOwners[id]!)])]; contactIds = [];
  }
  if (companyIds.some((id) => !companyRecords.value.some((record) => record.company_id === id && typeof record.contact_count === 'number'))) {
    error.value = 'The complete company selection scope is not available. Refresh contacts before changing a company blacklist. Nothing was changed.'; return;
  }
  mutating.value = true; error.value = ''; notice.value = '';
  try {
    await props.request('/outreach/blacklist' + (remove ? '/remove' : ''), { method: 'POST', body: {
      contact_ids: contactIds, company_ids: companyIds, address_ids: addressIds, reason: blacklistReason.value.trim(),
    } });
    clearSelection(); blacklistReason.value = '';
    await refresh();
    notice.value = remove ? 'Selected manual blacklists removed. Opt-outs, other restrictions and historic counts are unchanged.'
      : 'Manual blacklists saved for the selected scope. Opt-outs and historic counts are unchanged.';
  } catch (caught: any) { error.value = caught.message; }
  finally { mutating.value = false; }
}
watch(filters, () => { offset.value = 0; clearTimeout(timer); timer = setTimeout(refresh, 180); });
watch(() => filters.view, () => { records.value = []; loading.value = true; });
watch(() => filters.sort, (sort) => { if (sort === 'relevance') filters.direction = 'desc'; else if (sort === 'priority') filters.direction = 'asc'; });
watch(pageSize, () => { offset.value = 0; refresh(); });
async function paginate(direction: number) {
  offset.value = Math.max(0, offset.value + direction * pageSize.value);
  try { await loadContacts(); } catch (caught: any) { error.value = caught.message; }
}
onMounted(refresh);
onUnmounted(() => { clearTimeout(timer); serial++; dashboardSerial++; });
defineExpose({ refresh });
</script>

<template>
  <div class="email-dashboard">
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="notice" class="notice" role="status" aria-label="Blacklist action result">{{ notice }}</p>
    <details class="card email-metrics" open>
      <summary>Dashboard totals <span>{{ knownNumber(metrics.total_contacts) }} recorded contacts · {{ knownNumber(metrics.recorded_contact_companies) }} represented companies</span></summary>
      <p class="email-metric-scope">Research contains {{ knownNumber(metrics.research_companies) }} companies. The email metrics below describe recorded contacts and their represented companies.</p>
      <div class="email-company-metrics" aria-label="Company metrics"><div v-for="[key, label] in companyMetrics" :key="key"><strong>{{ knownNumber(metrics[key]) }}</strong><span>{{ label }}</span></div></div>
      <div class="email-contact-metrics" aria-label="Decision-maker metrics"><div v-for="[key, label] in decisionMetrics" :key="key"><strong>{{ knownNumber(metrics[key]) }}</strong><span>{{ label }}</span></div></div>
      <p class="field-note">P1/P2/P3 count identified people with current, source-supported company roles. Relevant totals additionally apply the selected company profile. Priority does not prove authority or permission to contact.</p>
      <div class="email-contact-metrics" aria-label="Contact metrics"><div v-for="[key, label] in contactMetrics" :key="key"><strong>{{ knownNumber(metrics[key]) }}</strong><span>{{ label }}</span></div></div>
      <p class="field-note">Production outreach and test activity are separate. {{ knownNumber(metrics.test_contacts_at_three_message_limit) }} contacts have reached three test messages; {{ knownNumber(metrics.budget_limited_contacts) }} are limited by the combined historical send budget. Neither is a company workforce count.</p>
    </details>
    <div class="email-views" aria-label="Email views"><button v-for="[key, label] in views" :key="key" :aria-label="label" :aria-pressed="filters.view === key" :class="{ active: filters.view === key }" @click="filters.view = key"><span>{{ label }}</span><small aria-hidden="true">{{ knownNumber(viewCounts[key]) }}</small></button></div>
    <section class="card email-list" aria-label="Outreach contacts">
      <div class="email-list-heading"><div><h2>{{ activeView }}</h2><p>{{ total }} matching contacts · source evidence and sending permission remain separate.</p></div><button class="secondary" :disabled="loading" @click="refresh">Refresh contacts</button></div>
      <div class="email-searchbar">
        <label>Find contact<input v-model="filters.q" placeholder="Company, person or email" /></label>
        <label>Sort contacts<select v-model="filters.sort"><option value="company">Company</option><option value="person">Person</option><option value="relevance">Business-profile relevance</option><option value="priority">Priority · P1 to P3</option><option value="production_sent_count">Contact production messages</option><option value="company_production_sent_count">Company production messages</option><option value="last_contact_at">Last contact (including test)</option><option value="created">Created date</option><option value="status">Contact status</option></select></label>
        <label>Sort direction<select v-model="filters.direction"><option value="asc">Ascending</option><option value="desc">Descending</option></select></label>
        <label>Contacts per page<select v-model.number="pageSize"><option :value="10">10</option><option :value="25">25</option><option :value="50">50</option><option :value="100">100</option></select></label>
      </div>
      <div class="email-role-filters" aria-label="Decision-maker filters">
        <label>Decision-maker role<select v-model="filters.role_scope"><option value="all">All recorded roles</option><option value="decision_makers">All decision-makers</option><option value="executive_leadership">P1 · Executive leadership</option><option value="department_leadership">P2 · Department heads / directors</option><option value="relevant_manager">P3 · Managers / specialists</option></select></label>
        <label>Business-profile relevance<select v-model="filters.relevance"><option value="all">All relevance levels</option><option value="matched">Matches selected company profile</option><option value="global">Global executive leadership</option><option value="not_relevant">Outside selected profile</option><option value="unknown">Unknown / insufficient role evidence</option></select></label>
      </div>
      <p class="email-role-scope">Role filters apply within the selected email view. Missing contacts remain available in Missing emails and All contacts. Company sorting ranks profile matches within each company.</p>
      <details class="email-advanced-filters"><summary>Additional filters</summary><div class="email-filter-grid"><label>Email origin<select v-model="filters.origin"><option value="">All origins</option><option value="published">Published</option><option value="generated_pattern">Generated pattern</option><option value="user_provided">User-provided</option><option value="unknown">Unknown</option></select></label><label>Email kind<select v-model="filters.kind"><option value="">All kinds</option><option value="individual_business">Individual business</option><option value="general_company">General company</option><option value="department">Department</option></select></label><label>Recorded combined count<select v-model="filters.sent_count"><option value="">All counts</option><option value="0">0</option><option value="1">1</option><option value="2">2</option><option value="3">3</option></select></label><label>Sending eligibility<select v-model="filters.eligibility"><option value="all">All</option><option value="eligible">Eligible</option><option value="blocked">Blocked / restricted</option></select></label><label>Restriction reason<input v-model="filters.reason" /></label></div></details>
      <p class="email-legend">Generate: false = directly published for the person; true = unverified pattern suggestion; unknown = unresolved or supplied history. General mailboxes stay separate.</p>
      <p v-if="rejectedPublishedRows" class="error" role="alert">{{ rejectedPublishedRows }} returned records lacked the required published individual evidence and are withheld from this view.</p>
      <div class="email-selection-bar"><label><input type="checkbox" :checked="allPageSelected" :disabled="!pageIds.length" @change="selectPage" />Select visible contacts</label><span>{{ selectedContacts.length }} contacts · {{ selectedCompanies.length }} companies selected</span><button class="text-button" :disabled="!selectionCount" @click="clearSelection">Clear selection</button></div>
      <div class="email-desktop-table table-scroll" :aria-busy="loading">
        <table><colgroup><col class="email-col-check" /><col class="email-col-person" /><col class="email-col-role" /><col class="email-col-address" /><col class="email-col-generate" /><col class="email-col-count" /><col class="email-col-status" /><col class="email-col-date" /><col class="email-col-action" /></colgroup><thead><tr><th>Select</th><th>Person / position</th><th>Role / priority / relevance</th><th>E-Mail</th><th>Generate</th><th>Sent / test</th><th>Status</th><th>Last contact</th><th>Actions</th></tr></thead>
          <tbody v-for="group in groups" :key="group.key + '-' + group.segment"><tr class="email-company-row"><th colspan="9"><div class="email-company-heading"><label><input v-if="group.info.company_id" type="checkbox" :checked="selectedCompanies.includes(group.info.company_id)" :aria-label="'Select company ' + group.info.company" @change="toggleCompany(group.info.company_id)" /><strong>{{ group.info.company || companyName(group.contacts[0]!) }}</strong></label><span>{{ knownNumber(group.info.contact_count) }} recorded contacts · Production {{ knownNumber(group.info.production_sent_count) }} · Test {{ knownNumber(group.info.test_sent_count) }}<template v-if="group.info.unknown_history_count"> · Unknown history {{ knownNumber(group.info.unknown_history_count) }}</template></span></div></th></tr>
            <tr v-for="contact in group.contacts" :key="contact.id" class="email-contact-row" :data-contact-id="contact.id"><td><input type="checkbox" :checked="selectedContacts.includes(contact.id)" :aria-label="'Select ' + contactName(contact) + ' for management'" @change="toggleContact(contact)" /></td><td><button class="email-person-button" :title="contactName(contact)" @click="emit('openContact', contact)">{{ contactName(contact) }}</button><small :title="contact.position || contact.title">{{ contact.position || contact.title || 'Role unknown' }}</small></td><td class="email-role-cell" :data-priority="contact.priority || 'unknown'"><div><strong class="email-priority">{{ contact.priority || '—' }}</strong><span :title="roleNames(contact)">{{ normalizedRole(contact) }}</span></div><small :title="relevanceContext(contact)">{{ relevanceLabel(contact) }}</small></td><td><span :title="individualEmail(contact) || 'No individual email'">{{ individualEmail(contact) || 'No individual email' }}</span></td><td><span class="email-generate" :class="{ uncertain: contact.generate === true }">{{ generate(contact) }}</span></td><td :title="'Production: ' + (contact.production_sent_count ?? 'unknown') + '; test: ' + (contact.test_sent_count ?? 'unknown') + '; combined historical budget: ' + (contact.sent_count ?? 'unknown')"><strong>{{ knownNumber(contact.production_sent_count) }}</strong><small>test {{ knownNumber(contact.test_sent_count) }}</small></td><td><span class="email-status" :class="{ stopped: contact.blacklisted || contact.unsubscribed, review: contact.generated_suggestion || contact.status_code === 'needs_review' }" :title="shortStatus(contact)">{{ shortStatus(contact) }}</span></td><td :title="dateTime(contact.last_contact_at)">{{ date(contact.last_contact_at) }}</td><td><button class="text-button" :aria-label="'Open details for ' + contactName(contact)" @click="emit('openContact', contact)">Details ↗</button><a v-if="evidenceUrl(contact)" class="email-role-source" :href="evidenceUrl(contact)!" target="_blank" rel="noopener noreferrer" :aria-label="'Source evidence for ' + contactName(contact)">Source ↗</a></td></tr>
          </tbody>
        </table>
      </div>
      <div class="email-mobile-list" :aria-busy="loading"><section v-for="group in groups" :key="group.key + '-' + group.segment" class="email-mobile-group"><div class="email-company-heading"><label><input v-if="group.info.company_id" type="checkbox" :checked="selectedCompanies.includes(group.info.company_id)" :aria-label="'Select company ' + group.info.company" @change="toggleCompany(group.info.company_id)" /><strong>{{ group.info.company || companyName(group.contacts[0]!) }}</strong></label><small>{{ knownNumber(group.info.contact_count) }} recorded contacts · Production {{ knownNumber(group.info.production_sent_count) }} · Test {{ knownNumber(group.info.test_sent_count) }}</small></div><article v-for="contact in group.contacts" :key="contact.id" class="email-mobile-card" :data-contact-id="contact.id"><div class="email-mobile-person"><input type="checkbox" :checked="selectedContacts.includes(contact.id)" :aria-label="'Select ' + contactName(contact) + ' for management'" @change="toggleContact(contact)" /><div><button class="email-person-button" @click="emit('openContact', contact)">{{ contactName(contact) }}</button><small>{{ contact.position || contact.title || 'Role unknown' }}</small></div><button class="text-button" :aria-label="'Open details for ' + contactName(contact)" @click="emit('openContact', contact)">Details</button></div><p class="email-mobile-role"><strong class="email-priority">{{ contact.priority || '—' }}</strong><span :title="roleNames(contact)">{{ normalizedRole(contact) }}</span><small :title="relevanceContext(contact)">{{ relevanceLabel(contact) }}</small><a v-if="evidenceUrl(contact)" :href="evidenceUrl(contact)!" target="_blank" rel="noopener noreferrer">Role source ↗</a></p><p class="email-mobile-address">{{ individualEmail(contact) || 'No individual email' }} <small>Generate {{ generate(contact) }}</small></p><div class="email-mobile-state"><span class="email-status">{{ shortStatus(contact) }}</span><span>Production {{ knownNumber(contact.production_sent_count) }} · Test {{ knownNumber(contact.test_sent_count) }}</span><span>Last: {{ date(contact.last_contact_at) }}</span></div></article></section></div>
      <p v-if="!visibleContacts.length && !loading" class="email-empty">No contacts match this view and its filters. No record was removed.</p>
      <div class="email-pagination"><button class="secondary" :disabled="loading || offset === 0" @click="paginate(-1)">← Previous</button><span>{{ visibleContacts.length ? `${offset + 1}–${offset + visibleContacts.length}` : '0' }} of {{ total }}</span><button class="secondary" :disabled="loading || offset + records.length >= total" @click="paginate(1)">Next →</button></div>
    </section>
    <form class="card email-bulk-actions" aria-label="Bulk blacklist actions" @submit.prevent="manageBlacklist(false)"><h3>Manage selected records</h3><p v-if="selectionCount" role="status" aria-label="Blacklist selection scope">Company selection covers {{ selectedCompanyContactCount }} recorded contacts, including contacts hidden by the current view. {{ additionalSelectedContacts }} additional contacts are selected individually. Overlapping selections apply once.</p><p v-else>Select contacts or an entire legal company above. Company actions cover all its recorded contacts, including records hidden by this view.</p><label>Blacklist scope<select v-model="blacklistScope"><option value="contact">Selected contacts / companies</option><option value="company">Companies of selected contacts</option><option value="email">Selected recorded emails only</option></select></label><label>Blacklist reason<input v-model="blacklistReason" :required="!!selectionCount" placeholder="Reason for this manual blacklist" /></label><div class="email-bulk-buttons"><button class="secondary" :disabled="!admin || !selectionCount || mutating">Blacklist selected</button><button type="button" class="secondary" :disabled="!admin || !selectionCount || mutating" @click="manageBlacklist(true)">Remove selected manual blacklists</button><button type="button" class="secondary" :disabled="!selectedContacts.length || mutating" @click="emit('draftSelected', [...selectedContacts])">Draft for {{ selectedContacts.length }} selected contacts</button></div><p v-if="blacklistScope === 'email'" class="field-note">Email scope blocks the exact recorded mailbox wherever it appears, including other contacts sharing that mailbox. A missing address prevents the entire action.</p><p class="field-note">Removing a manual blacklist preserves unsubscribes, separate email restrictions and historic counters. Checkboxes never send messages. Drafts use individually selected contacts, not implicit company enrolment.</p></form>
  </div>
</template>
