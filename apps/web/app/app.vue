<script setup lang="ts">
type Row = Record<string, any>;
const user = ref<Row | null>(null),
  boot = ref(true),
  busy = ref(false),
  error = ref(""),
  view = ref("new");
const publicUnsubscribe = ref(false), unsubscribeToken = ref('');
const username = ref(""),
  password = ref(""),
  profiles = ref<Row[]>([]),
  runs = ref<Row[]>([]),
  setup = ref<Row>({}),
  areas = ref<Row[]>([]),
  selectedAreas = ref<Row[]>([]),
  areaQuery = ref("");
const activeRun = ref<Row | null>(null),
  results = ref<Row[]>([]),
  outcome = ref("qualified"),
  contactFilter = ref("all"),
  offset = ref(0),
  detail = ref<Row | null>(null),
  detailTab = ref("facts");
const legalForms = [
  "GmbH",
  "UG (haftungsbeschränkt)",
  "AG",
  "OHG",
  "KG",
  "GmbH & Co. KG",
  "e.K.",
];
const form = reactive({
  title: "",
  geography_mode: "municipality",
  profile_ids: [] as string[],
  legal_forms: legalForms.slice(0, 6),
  max_candidates: 200,
  target_results: 50,
  max_pages: 8,
  max_websites: 200,
  include_review: true,
  refresh: false,
  source: "overture",
  csv_text: "",
  bounds: "13.38,52.51,13.41,52.53",
});
const profileEdit = ref<Row | null>(null),
  profileForm = reactive({
    name: "",
    keywords: "",
    exclusions: "",
    taxonomy: "",
  }),
  taxonomyInfo = ref<Row | null>(null);
const review = reactive({
  claim: "identity/registration",
  state: "manually_verified",
  reference: "",
  notes: "",
});
const isActive = computed(
  () =>
    activeRun.value && ["queued", "running"].includes(activeRun.value.status),
);
const count = (key: string) => activeRun.value?.counters?.[key] ?? 0;
const quality = computed<Row>(() => activeRun.value?.quality || {});
const decisionMakers = computed<Row[]>(() => Array.isArray(detail.value?.data?.decision_makers)
  ? detail.value!.data.decision_makers.filter((person: Row) => person && typeof person.name === 'string') : []);
const decisionRoleScope = ref('all'), decisionRelevanceScope = ref('all');
const visibleDecisionMakers = computed(() => decisionMakers.value.filter((person) =>
  (decisionRoleScope.value === 'all' || decisionRoleScope.value === 'decision_makers' ? decisionRoleScope.value === 'all' || person.is_decision_maker === true : person.is_decision_maker === true && person.role_category === decisionRoleScope.value)
  && (decisionRelevanceScope.value === 'all' || decisionRelevanceScope.value === 'matched' ? decisionRelevanceScope.value === 'all' || ['high', 'relevant'].includes(person.business_profile_relevance?.status) : (person.business_profile_relevance?.status || 'unknown') === decisionRelevanceScope.value)));
const publishedContacts = computed<Row[]>(() => Array.isArray(detail.value?.data?.contacts)
  ? detail.value!.data.contacts.filter((contact: Row) => contact && typeof contact.value === 'string') : []);
const companyContacts = computed(() => publishedContacts.value.filter((contact) => contact.association === 'company'));
const executiveMetricLabels: Record<string, string> = {
  decision_maker_companies: 'Companies with identified management',
  attributed_email_companies: 'Companies with an attributed individual work email',
  total_decision_makers: 'Named decision-makers',
  generic_only_companies: 'Companies with only a generic contact',
  no_email_companies: 'Companies without a discoverable email',
  senior_management_companies: 'Companies with other senior management',
};
const emailClassificationLabels: Record<string, string> = {
  publicly_attributed_work_email: 'Publicly attributed individual work email',
  needs_verification: 'Needs verification',
  generic_company_email: 'Generic company email only',
  not_found: 'Individual work email not found',
};
const publishedTitles = (person: Row) => (Array.isArray(person.titles) ? person.titles : [person.title])
  .filter((title: unknown) => typeof title === 'string' && title.trim()).join(' · ') || 'Unknown';
const individualEmail = (person: Row) => person.email_classification === 'publicly_attributed_work_email'
  && typeof person.email === 'string' && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(person.email)
  && !/^(?:info|kontakt|contact|office|hello|email|mail|zentrale|service|enquiries|inquiries|sales|vertrieb|anfrage|anfragen|team)@/i.test(person.email)
  ? person.email : null;
const phoneKey = (value: unknown) => {
  if (typeof value !== 'string') return '';
  let text = value.trim();
  try { text = decodeURIComponent(text); } catch { /* Retain the published value if URI encoding is malformed. */ }
  if (/^(?:\+|00)/.test(text)) text = text.replaceAll('(0)', '');
  const digits = text.replace(/\D/g, '');
  if (digits.startsWith('00')) return '+' + digits.slice(2);
  if (text.startsWith('+')) return '+' + digits;
  return digits.startsWith('0') ? '+49' + digits.slice(1) : digits;
};
const unconfirmedContacts = computed(() => {
  const emails = new Set(decisionMakers.value.flatMap((person) => {
    const email = individualEmail(person);
    return email ? [email.trim().toLowerCase()] : [];
  }));
  const phones = new Set(decisionMakers.value.map((person) => phoneKey(person.phone)).filter(Boolean));
  return publishedContacts.value.filter((contact) =>
    contact.association !== 'company' && contact.association !== 'published_person_contact'
    && !(contact.kind === 'email' && emails.has(contact.value.trim().toLowerCase()))
    && !(contact.kind === 'phone' && phones.has(phoneKey(contact.value))));
});
const personClassification = (person: Row) => emailClassificationLabels[
  person.email_classification === 'publicly_attributed_work_email' && !individualEmail(person) ? 'needs_verification' : person.email_classification
] || 'Evidence classification unavailable';
const personSources = (person: Row) => [
  ['person_source_url', 'Person source'], ['position_source_url', 'Position source'],
  ['email_source_url', 'Email source'], ['phone_source_url', 'Telephone source'],
].filter(([key]) => typeof person[key!] === 'string' && person[key!]);
const qualityLabels: Record<string, string> = {
  usable_contact: 'Usable published contact', general_email: 'General company email', telephone: 'Telephone',
  management_names: 'Management names', management_email: 'Published management email',
  person_business_email: 'Published person business email', explicit_owners: 'Explicitly identified owners',
    director_names: 'Named managing directors (explicit title)', director_email: 'Published director-specific email',
    owner_business_email: 'Published owner-specific email',
  verified_service_categories: 'Company-site service categories', legal_name: 'Legal company name', legal_form: 'Legal form',
  legal_notice: 'Impressum / legal notice', registered_address: 'Registered address', geographic_evidence: 'Office geographic evidence', service_areas: 'Explicit service areas',
};
const provenance = (d: Row) => Array.from(new Set((d.candidate_ids || []).map((id: string) => id.startsWith('osm:') ? 'OpenStreetMap' : id.startsWith('csv:') ? 'Authorised CSV' : 'Overture'))).join(' + ');
const categoryLabels: Record<string, string> = {
  it_consultant: 'IT consulting', b2b_marketing_consultant: 'B2B marketing consulting',
  marketing_agency: 'Marketing agencies', advertising_agency: 'Advertising agencies',
  internet_marketing_service: 'Online marketing services', automation_service: 'Automation services',
  business_consulting: 'Business consulting', management_consulting: 'Management consulting',
  marketing_consultant: 'Marketing consulting', manufacturing_and_industrial_consultant: 'Industrial and engineering consulting',
};
const categoryLabel = (key: string) => categoryLabels[key] || key.replaceAll('_', ' ');
const isValidationProfile = (p: Row) => /^Validation\s*[·–—-]/i.test(p.name);
const agencyChoice = computed(() => profiles.value.find((p: Row) => !isValidationProfile(p) && p.taxonomy.includes('marketing_agency')));
function profileScope(p: Row) {
  const keys: string[] = p.taxonomy;
  if (keys.length === 1 && keys[0] === 'b2b_marketing_consultant')
    return 'B2B consulting category. Marketing and advertising agency categories are a separate choice.';
  if (keys.length === 1 && keys[0] === 'it_consultant')
    return 'IT consulting category. Add the automation profile to also search automation service listings.';
  return keys.map(categoryLabel).join(' · ');
}
const candidateAudit = ref<Row[]>([]), auditLoaded = ref(false), auditMore = ref(false);
const continuationWebsites = ref(50);
async function loadCandidateAudit(more = false) {
  await action(async () => {
    const batch = await api(`/runs/${activeRun.value!.id}/candidates?offset=${more ? candidateAudit.value.length : 0}`);
    candidateAudit.value = more ? candidateAudit.value.concat(batch) : batch;
    auditLoaded.value = true; auditMore.value = batch.length === 50;
  });
}
const date = (v: any) =>
  v
    ? new Date(v).toLocaleString("de-DE", {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "—";
const label = (v: string) => v?.replaceAll("_", " ");
let poll: ReturnType<typeof setInterval> | undefined,
  searchTimer: ReturnType<typeof setTimeout> | undefined;
async function api(path: string, options: Row = {}) {
  try {
    return await $fetch<any>("/api" + path, {
      ...options,
      headers: {
        ...(options.method ? { "x-csrf-token": user.value?.csrf || "" } : {}),
        ...options.headers,
      },
    });
  } catch (e: any) {
    if (e.status === 401 && user.value) {
      user.value = null;
      view.value = "new";
    }
    throw Object.assign(new Error(
      typeof e.data?.detail === "string"
        ? e.data.detail
        : JSON.stringify(e.data?.detail || e.message),
    ), { status: e.status || e.statusCode });
  }
}
async function action(fn: () => Promise<any>) {
  busy.value = true;
  error.value = "";
  try {
    await fn();
  } catch (e: any) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
async function loadBase() {
  [profiles.value, runs.value, setup.value] = await Promise.all([
    api("/profiles"),
    api("/runs"),
    api("/setup"),
  ]);
  await searchAreas();
}
async function login() {
  await action(async () => {
    user.value = await api("/auth/login", {
      method: "POST",
      body: { username: username.value, password: password.value },
    });
    password.value = "";
    await loadBase();
  });
}
async function logout() {
  await action(async () => {
    await api("/auth/logout", { method: "POST" });
    user.value = null;
    detail.value = null;
    activeRun.value = null;
  });
}
async function searchAreas() {
  if (form.geography_mode === "bbox") return;
  areas.value = await api(
    "/areas?q=" +
      encodeURIComponent(areaQuery.value) +
      "&kind=" +
      form.geography_mode,
  );
}
watch(areaQuery, () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => action(searchAreas), 250);
});
watch(
  () => form.geography_mode,
  () => {
    selectedAreas.value = [];
    areaQuery.value = "";
    action(searchAreas);
  },
);
function addArea(a: Row) {
  if (!selectedAreas.value.some((x) => x.id === a.id))
    selectedAreas.value.push(a);
}
async function startRun() {
  await action(async () => {
    const payload = {
      title:
        form.title ||
        "Company research · " + new Date().toLocaleDateString("de-DE"),
      country: "DE",
      geography_mode: form.geography_mode,
      area_ids: selectedAreas.value.map((a) => a.id),
      bbox:
        form.geography_mode === "bbox"
          ? form.bounds.split(",").map(Number)
          : null,
      profile_ids: form.profile_ids,
      legal_forms: form.legal_forms,
      max_candidates: form.max_candidates,
      target_results: form.target_results,
      max_pages: form.max_pages,
      max_websites: form.max_websites,
      include_review: form.include_review,
      refresh: form.refresh,
      source: form.source,
      csv_text: form.source === "csv" ? form.csv_text : null,
    };
    activeRun.value = await api("/runs", { method: "POST", body: payload });
    view.value = "run";
    outcome.value = "qualified";
    contactFilter.value = "all";
    offset.value = 0;
    await refreshRun();
    runs.value = await api("/runs");
  });
}
async function openRun(run: Row) {
  await action(async () => {
    activeRun.value = await api("/runs/" + run.id);
    outcome.value = "qualified";
    contactFilter.value = "all";
    offset.value = 0;
    view.value = "run";
    await loadResults();
  });
}
async function loadResults() {
  if (!activeRun.value) return;
  const runId = activeRun.value.id, selectedOutcome = outcome.value, selectedContact = contactFilter.value, selectedOffset = offset.value;
  const batch = await api(`/runs/${runId}/results?outcome=${selectedOutcome}&offset=${selectedOffset}&contact_filter=${selectedContact}`);
  if (activeRun.value?.id === runId && outcome.value === selectedOutcome && contactFilter.value === selectedContact && offset.value === selectedOffset)
    results.value = batch;
}
async function refreshRun() {
  if (!activeRun.value) return;
  activeRun.value = await api("/runs/" + activeRun.value.id);
  await loadResults();
  auditLoaded.value = false;
}
watch([outcome, contactFilter], () => {
  offset.value = 0;
  action(loadResults);
});
async function runCommand(command: string) {
  await action(async () => {
    await api(`/runs/${activeRun.value!.id}/${command}`, { method: "POST" });
    await refreshRun();
  });
}
async function continueRun() {
  await action(async () => {
    await api(`/runs/${activeRun.value!.id}/continue`, { method: "POST", body: { additional_candidates: 200, additional_websites: continuationWebsites.value } });
    await refreshRun();
  });
}
async function download() {
  await action(async () => {
    let result = await api(`/runs/${activeRun.value!.id}/export`, {
      method: "POST",
    });
    for (let i = 0; result.status !== "ready" && i < 30; i++) {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      result = await api(`/runs/${activeRun.value!.id}/export`, {
        method: "POST",
      });
    }
    if (result.status !== "ready")
      throw new Error("Export is queued. Try the download again shortly.");
    window.location.assign(result.url);
  });
}
async function openCompany(row: Row) {
  await action(async () => {
    detail.value = await api(
      `/companies/${row.company_id}?run_id=${activeRun.value!.id}`,
    );
    detailTab.value = "facts";
  });
}
function editProfile(p: Row | null) {
  profileEdit.value = p || {};
  profileForm.name = p?.name || "";
  profileForm.keywords = p?.keywords?.join("\n") || "";
  profileForm.exclusions = p?.exclusions?.join("\n") || "";
  profileForm.taxonomy = p?.taxonomy?.join("\n") || "";
}
const lines = (s: string) =>
  s
    .split("\n")
    .map((x) => x.trim())
    .filter(Boolean);
async function saveProfile() {
  await action(async () => {
    await api(
      "/profiles" + (profileEdit.value?.id ? "/" + profileEdit.value.id : ""),
      {
        method: profileEdit.value?.id ? "PUT" : "POST",
        body: {
          name: profileForm.name,
          keywords: lines(profileForm.keywords),
          exclusions: lines(profileForm.exclusions),
          taxonomy: lines(profileForm.taxonomy),
        },
      },
    );
    profiles.value = await api("/profiles");
    profileEdit.value = null;
  });
}
async function removeProfile(p: Row) {
  if (
    !confirm(
      "Delete this saved profile? Existing run filters remain preserved.",
    )
  )
    return;
  await action(async () => {
    await api("/profiles/" + p.id, { method: "DELETE" });
    profiles.value = await api("/profiles");
  });
}
async function saveCheck() {
  await action(async () => {
    await api(`/companies/${detail.value!.id}/checks`, {
      method: "POST",
      body: review,
    });
    detail.value = await api(
      `/companies/${detail.value!.id}?run_id=${activeRun.value!.id}`,
    );
    review.notes = "";
    review.reference = "";
  });
}
async function suppress(value?: string) {
  if (
    !confirm(
      value
        ? "Suppress this contact across stored results and future exports?"
        : "Remove and suppress this company across stored results and exports?",
    )
  )
    return;
  await action(async () => {
    const id = detail.value!.id;
    await api(`/companies/${id}/` + (value ? "suppress-contact" : "suppress"), {
      method: "POST",
      body: value ? { value } : undefined,
    });
    if (value)
      detail.value = await api(
        `/companies/${id}?run_id=${activeRun.value!.id}`,
      );
    else detail.value = null;
    await refreshRun();
  });
}
const safeLink = (s: unknown) => {
  if (typeof s !== 'string' || /[\s<>]/.test(s)) return false;
  try {
    const link = new URL(s);
    return ['http:', 'https:'].includes(link.protocol) && !!link.hostname && !link.username && !link.password;
  } catch { return false; }
};
async function copy(s: string) {
  await action(() => navigator.clipboard.writeText(s));
}
async function csvFile(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0];
  if (file) {
    if (file.size > 250000) {
      error.value = "CSV must be at most 250 KB.";
      return;
    }
    form.csv_text = await file.text();
  }
}
onMounted(async () => {
  const unsubscribe = window.location.pathname.match(/^\/unsubscribe(?:\/([^/]+))?\/?$/);
  if (unsubscribe) {
    publicUnsubscribe.value = true;
    try { unsubscribeToken.value = decodeURIComponent(unsubscribe[1] || ''); } catch { unsubscribeToken.value = ''; }
    boot.value = false;
    return;
  }
  try {
    user.value = await api("/auth/me");
    await loadBase();
  } catch {
  } finally {
    boot.value = false;
  }
  poll = setInterval(async () => {
    if (user.value && view.value === "run" && isActive.value) {
      try {
        await refreshRun();
      } catch (e: any) {
        error.value = e.message;
      }
    }
  }, 2500);
});
onUnmounted(() => {
  clearInterval(poll);
  clearTimeout(searchTimer);
});
</script>

<template>
  <PublicUnsubscribe v-if="publicUnsubscribe" :token="unsubscribeToken" />
  <div v-else-if="boot" class="boot">Loading CompanyScout…</div>
  <div v-else-if="!user" class="login-page">
    <div class="login-story">
      <div class="brand"><span class="brand-icon">⌖</span> CompanyScout</div>
      <div>
        <div class="eyebrow">LESS SEARCHING. MORE CERTAINTY.</div>
        <h1>Find the company.<br />Keep the evidence.</h1>
        <p>
          Regional company research, from discovery to a workbook you can trace
          back to its sources.
        </p>
        <div class="login-grid">
          <span>01 / Discover</span><span>02 / Research</span
          ><span>03 / Review</span><span>04 / Export</span>
        </div>
      </div>
      <small>INTERNAL WORKSPACE · GERMANY</small>
    </div>
    <form class="login-form" @submit.prevent="login">
      <span class="eyebrow">YOUR RESEARCH WORKSPACE</span>
      <h2>Welcome back.</h2>
      <p class="muted">Sign in to continue your company research.</p>
      <label
        >Username<input
          v-model="username"
          autocomplete="username"
          required /></label
      ><label
        >Password<input
          v-model="password"
          type="password"
          autocomplete="current-password"
          required
      /></label>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <button class="primary" :disabled="busy">
        {{ busy ? "Signing in…" : "Sign in →" }}</button
      ><small>Access is managed by your internal administrator.</small>
    </form>
  </div>
  <div v-else class="app-shell">
    <aside class="sidebar">
      <a class="brand" href="#" @click.prevent="view = 'new'"
        ><span class="brand-icon">⌖</span>CompanyScout</a
      >
      <div class="workspace-tag">
        <span class="dot"></span> INTERNAL WORKSPACE
      </div>
      <div class="nav-label">RESEARCH</div>
      <nav>
        <button :class="{ selected: view === 'new' }" @click="view = 'new'">
          ＋ <span>New research</span><span class="nav-arrow">↗</span></button
        ><button
          :class="{ selected: view === 'history' || view === 'run' }"
          @click="
            view = 'history';
            action(async () => {
              runs = await api('/runs');
            });
          "
        >
          ◷ <span>Run history</span
          ><span class="nav-count">{{ runs.length }}</span></button
        ><button
          :class="{ selected: view === 'profiles' }"
          @click="view = 'profiles'"
        >
          ☷ <span>Business profiles</span>
        </button>
        <button aria-label="Emails" :class="{ selected: view === 'outreach' }" @click="detail = null; view = 'outreach'">
          ✉ <span>Emails</span>
        </button>
      </nav>
      <div class="sidebar-bottom">
        <div class="account">
          <div class="avatar">
            {{ user.username.slice(0, 1).toUpperCase() }}
          </div>
          <div>
            <strong>{{ user.username }}</strong
            ><small>Internal researcher</small>
          </div>
          <button aria-label="Sign out" title="Sign out" @click="logout">
            ↪
          </button>
        </div>
      </div>
    </aside>
    <main>
      <header class="topbar">
        <span
          >Workspace <span class="slash">/</span>
          {{
            view === "new"
              ? "New research"
              : view === "profiles"
                ? "Business profiles"
                : view === "outreach"
                  ? "Emails"
                : view === "run"
                  ? "Research detail"
                  : "Run history"
          }}</span
        ><span class="country"
          ><span>●</span> Germany <span class="de-flag"></span
        ></span>
      </header>
      <div class="content">
        <div v-if="error" class="error global-error" role="alert">
          {{ error
          }}<button aria-label="Dismiss error" @click="error = ''">×</button>
        </div>
        <template v-if="view === 'new'"
          ><div class="page-heading">
            <div>
              <div class="eyebrow">COMPANY DISCOVERY</div>
              <h1>A clearer view of your market.</h1>
              <p>
                Choose a region and a business profile. We’ll research the
                public evidence.
              </p>
            </div>
            <span class="outline-tag">DE / GERMANY</span>
          </div>
          <div v-if="!setup.area_count" class="notice">
            <strong>Geography setup required</strong>
            <p>{{ setup.message }}</p>
          </div>
          <form class="research-layout" @submit.prevent="startRun">
            <div class="form-stack">
              <section class="card">
                <div class="section-title">
                  <span class="step">01</span>
                  <div>
                    <h2>Where are you looking?</h2>
                    <p>
                      Companies with a physical office in your selected areas.
                    </p>
                  </div>
                </div>
                <div class="segmented">
                  <button
                    v-for="m in [
                      ['municipality', 'Cities & municipalities'],
                      ['state', 'Federal states'],
                      ['bbox', 'Custom bounds'],
                    ]"
                    :key="m[0]"
                    type="button"
                    :class="{ active: form.geography_mode === m[0] }"
                    @click="form.geography_mode = m[0]!"
                  >
                    {{ m[1] }}
                  </button>
                </div>
                <template v-if="form.geography_mode !== 'bbox'"
                  ><label class="search-label"
                    >{{
                      form.geography_mode === "state"
                        ? "Find a federal state"
                        : "Find a city or municipality"
                    }}
                    <div class="input-icon">
                      <span>⌕</span
                      ><input
                        v-model="areaQuery"
                        placeholder="Search your local geography catalog…"
                      /></div
                  ></label>
                  <div v-if="selectedAreas.length" class="chips">
                    <button
                      v-for="a in selectedAreas"
                      :key="a.id"
                      type="button"
                      @click="
                        selectedAreas = selectedAreas.filter(
                          (x) => x.id !== a.id,
                        )
                      "
                    >
                      {{ a.name }} <span>×</span>
                    </button>
                  </div>
                  <div class="area-list">
                    <button
                      v-for="a in areas"
                      :key="a.id"
                      type="button"
                      @click="addArea(a)"
                    >
                      <span
                        ><strong>{{ a.name }}</strong
                        ><small
                          >{{ a.state
                          }}{{ a.district ? " · " + a.district : "" }} · AGS
                          {{ a.ags }}</small
                        ></span
                      ><span>{{
                        selectedAreas.some((x) => x.id === a.id) ? "✓" : "＋"
                      }}</span>
                    </button>
                    <p v-if="!areas.length" class="empty-small">
                      {{
                        setup.area_count
                          ? "No matching locations. Try another name."
                          : "Import the official BKG catalog to search locations."
                      }}
                    </p>
                  </div></template
                >
                <label v-else
                  >Diagnostic bounding box: west, south, east, north<input
                    v-model="form.bounds"
                    required
                  /><small
                    >Germany only. Maximum 0.25 square degrees. Coordinates use
                    WGS84.</small
                  ></label
                >
                <div class="field-note">
                  ⓘ Multiple areas are combined. A registered headquarters and
                  an office location are recorded separately.
                </div>
              </section>
              <section class="card">
                <div class="section-title">
                  <span class="step">02</span>
                  <div>
                    <h2>What kind of company?</h2>
                    <p>
                      Any selected profile can match. Exclusions take
                      precedence. Categories select map candidates; website evidence is still required for qualification.
                    </p>
                  </div>
                </div>
                <div class="profile-grid">
                  <label
                    v-for="p in profiles"
                    :key="p.id"
                    class="profile-choice"
                    :class="{ checked: form.profile_ids.includes(p.id) }"
                    ><input
                      v-model="form.profile_ids"
                      type="checkbox"
                      :value="p.id"
                      :aria-label="p.name"
                    />
                    <div>
                      <strong>{{ p.name }}</strong
                      ><small v-if="isValidationProfile(p)" class="validation-label">Saved validation profile</small>
                      <small>{{ profileScope(p) }}</small>
                      <span class="profile-categories" aria-label="Searched discovery categories">
                        <span v-for="key in p.taxonomy" :key="key">{{ categoryLabel(key) }} <code>{{ key }}</code></span>
                      </span>
                    </div></label
                  >
                </div>
                <p v-if="!profiles.length" class="notice">
                  No saved profiles. Run the seed-profiles setup command or
                  create a business profile.
                </p>
                <p v-if="agencyChoice" class="field-note">For marketing agency listings, select “{{ agencyChoice.name }}”. “Marketing consulting” keeps its B2B consulting scope. Multiple profiles search the union of their categories, including matching Overture primary, alternate and hierarchy categories.</p>
                <p class="field-note">Overture retains candidates up to the candidate limit. Combining profiles can move a company beyond that limit. Use a larger candidate pool with a separate, smaller website-attempt budget for wider discovery.</p>
                <label>Discovery source<select v-model="form.source">
                  <option value="overture">Overture</option>
                  <option v-if="setup.discovery_sources?.includes('osm')" value="osm">OpenStreetMap</option>
                  <option v-if="setup.discovery_sources?.includes('both')" value="both">Both</option>
                  <option value="csv">Authorised CSV import</option>
                </select></label>
                <p v-if="['osm', 'both'].includes(form.source)" class="field-note">
                  OpenStreetMap uses locally imported Geofabrik extracts. Available regions:
                  {{ setup.osm_regions?.map((r: Row) => r.name).join(', ') || 'none imported' }}.
                  IT, business and marketing consulting mappings are implemented; site evidence is still required.
                </p>
                <div class="subheading">Published legal forms</div>
                <div class="legal-options">
                  <label v-for="f in legalForms" :key="f"
                    ><input
                      v-model="form.legal_forms"
                      type="checkbox"
                      :value="f"
                    />{{ f }}</label
                  >
                </div>
                <p class="field-note">
                  Legal form is established from company-site evidence. An
                  unknown form goes to review.
                </p>
              </section>
              <section class="card">
                <div class="section-title">
                  <span class="step">03</span>
                  <div>
                    <h2>Set the research boundaries.</h2>
                    <p>
                      Control the size of your run and how data is collected.
                    </p>
                  </div>
                </div>
                <label
                  >Run name <span class="muted">(optional)</span
                  ><input
                    v-model="form.title"
                    placeholder="e.g. IT consultants · Berlin"
                    maxlength="160"
                /></label>
                <div class="form-grid">
                  <label
                    >Maximum candidates<input
                      v-model.number="form.max_candidates"
                      type="number"
                      min="1"
                      max="1000"
                      required /></label
                  ><label
                    >Target qualifying companies<input
                      v-model.number="form.target_results"
                      type="number"
                      min="1"
                      :max="form.max_candidates"
                      required /></label
                  ><label
                    >Pages per website<input
                      v-model.number="form.max_pages"
                      type="number"
                      min="1"
                      max="20"
                      required /></label
                  ><label
                    >Maximum websites attempted<input
                      v-model.number="form.max_websites"
                      type="number"
                      min="1"
                      max="1000"
                      required
                  /></label>
                </div>
                <label class="check-line"
                  ><input
                    v-model="form.include_review"
                    type="checkbox"
                  />Include a separate “Needs review” worksheet</label
                ><label class="check-line"
                  ><input v-model="form.refresh" type="checkbox" />Refresh
                  websites instead of reusing recent collected facts</label
                >
                <details class="import">
                  <summary>
                    Authorised CSV import details
                  </summary>
                  <template v-if="form.source === 'csv'"
                    ><label
                      >CSV file (up to 250 KB)<input
                        type="file"
                        accept=".csv,text/csv"
                        @change="csvFile" /></label
                    ><label
                      >CSV content<textarea
                        v-model="form.csv_text"
                        rows="5"
                        placeholder="name,website"
                      /></label
                    ><small
                      >Required columns: name,website. Imported coordinates need
                      office verification; they do not automatically qualify a
                      company.</small
                    ></template
                  >
                </details>
              </section>
            </div>
            <aside class="run-summary card">
              <div class="eyebrow">YOUR RESEARCH BRIEF</div>
              <h2>Ready when you are.</h2>
              <div class="summary-item">
                <span>Geography</span
                ><strong>{{
                  selectedAreas.length
                    ? selectedAreas.map((a) => a.name).join(", ")
                    : form.geography_mode === "bbox"
                      ? "Custom diagnostic area"
                      : "Choose an area"
                }}</strong>
              </div>
              <div class="summary-item">
                <span>Business profiles</span
                ><strong>{{ form.profile_ids.length }} selected</strong>
              </div>
              <div class="summary-item">
                <span>Candidate ceiling</span
                ><strong>{{ form.max_candidates }} companies</strong>
              </div>
              <div class="summary-item">
                <span>Target results</span
                ><strong>{{ form.target_results }} qualifying companies</strong>
              </div>
              <button
                class="primary start-button"
                :disabled="
                  busy ||
                  !form.profile_ids.length ||
                  !form.legal_forms.length ||
                  (form.geography_mode !== 'bbox' && !selectedAreas.length)
                "
              >
                {{ busy ? "Creating research…" : "Start research" }}
                <span>↗</span>
              </button>
              <p class="summary-help">
                Your run continues in the background.<br />Come back here to
                review the results.
              </p>
              <hr />
              <div class="source-heading">OPEN DATA. CLEAR SOURCES.</div>
              <p class="source-copy">
                Discovery from Overture and OpenStreetMap.<br />Boundaries from BKG
                VG250.<br />Details from company websites.
              </p>
              <p class="fine-print">
                Source coverage is incomplete. Website disclosures are company
                statements, not independent registry verification.
              </p>
            </aside>
          </form>
        </template>
        <template v-if="view === 'history'"
          ><div class="page-heading">
            <div>
              <div class="eyebrow">YOUR WORKSPACE</div>
              <h1>Research, with a record.</h1>
              <p>
                Every run keeps its filters, dataset release, and collected
                evidence.
              </p>
            </div>
            <button class="primary" @click="view = 'new'">
              ＋ New research
            </button>
          </div>
          <div class="card table-card">
            <table>
              <thead>
                <tr>
                  <th>Research run</th>
                  <th>Status</th>
                  <th>Qualified / discovered</th>
                  <th>Dataset</th>
                  <th>Created</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in runs" :key="r.id" @click="openRun(r)">
                  <td>
                    <button class="text-button">{{ r.title }}</button
                    ><small>{{
                      r.config.areas?.map((a: Row) => a.name).join(", ")
                    }}</small>
                  </td>
                  <td>
                    <span class="badge" :class="r.status">{{
                      label(r.status)
                    }}</span>
                  </td>
                  <td>
                    {{ r.counters.qualified || 0 }} /
                    {{ r.counters.discovered ?? "—" }}
                  </td>
                  <td>{{ r.dataset.release || r.config.source }}</td>
                  <td>{{ date(r.created) }}</td>
                  <td>↗</td>
                </tr>
              </tbody>
            </table>
            <div v-if="!runs.length" class="empty">
              <span>⌕</span>
              <h2>Your first discovery starts here.</h2>
              <p>
                Set a geography and business profile to create your first
                research run.
              </p>
              <button class="primary" @click="view = 'new'">
                Create research
              </button>
            </div>
          </div></template
        >
        <template v-if="view === 'run' && activeRun"
          ><div class="page-heading">
            <div>
              <button
                class="back-link"
                @click="
                  view = 'history';
                  action(async () => {
                    runs = await api('/runs');
                  });
                "
              >
                ← Run history
              </button>
              <h1>{{ activeRun.title }}</h1>
              <p>
                {{
                  activeRun.config.areas?.map((a: Row) => a.name).join(" ∪ ")
                }}
                ·
                {{
                  activeRun.config.profiles?.map((p: Row) => p.name).join(", ")
                }}
              </p>
            </div>
            <div class="run-actions">
              <span class="badge" :class="activeRun.status">{{
                label(activeRun.status)
              }}</span
              ><button
                v-if="isActive"
                class="secondary"
                :disabled="activeRun.cancel_requested || busy"
                @click="runCommand('cancel')"
              >
                {{
                  activeRun.cancel_requested
                    ? "Stopping crawler…"
                    : "Cancel run"
                }}</button
              ><button
                v-if="
                  ['failed', 'interrupted', 'cancelled'].includes(
                    activeRun.status,
                  )
                "
                class="secondary"
                :disabled="busy"
                @click="runCommand('retry')"
              >
                Resume saved checkpoints
              </button>
              <template v-if="!isActive && activeRun.progress?.can_continue">
                <label>Additional website attempts<select v-model.number="continuationWebsites"><option :value="20">20</option><option :value="50">50</option><option :value="100">100</option><option :value="200">200</option></select></label>
                <button class="secondary" :disabled="busy" @click="continueRun">Continue saved candidates</button>
              </template>
            </div>
          </div>
          <div class="progress-card card">
            <div class="progress-top">
              <strong
                ><span v-if="isActive" class="pulse dot"></span
                >{{ label(activeRun.phase) }}</strong
              ><small
                >{{
                  activeRun.dataset.release
                    ? (activeRun.config.source === 'both' ? 'Both · Overture ' : 'Overture ') + activeRun.dataset.release
                    : activeRun.config.source === "csv"
                      ? "Authorised CSV"
                      : activeRun.config.source === 'osm' ? 'OpenStreetMap / Geofabrik' : "Dataset release pending"
                }}
                · {{ date(activeRun.created) }}</small
              >
            </div>
            <div class="counters">
              <div
                v-for="[key, name] in [
                  ['discovered', 'Discovered'],
                  ['deferred', 'Deferred candidates'],
                  ['no_usable_website', 'Without usable website'],
                  ['processed', 'Processed'],
                  ['qualified', 'Qualified'],
                  ['excluded', 'Excluded'],
                  ['needs_review', 'Need review'],
                  ['websites_attempted', 'Websites attempted'],
                  ['pages', 'Pages collected'],
                ]"
                :key="key"
              >
                <strong>{{ count(key!) }}</strong
                ><span>{{ name }}</span>
              </div>
            </div>
            <div v-if="isActive" class="live-note">
              {{
                activeRun.cancel_requested
                  ? "Cancellation requested. Waiting for the crawler process to terminate."
                  : "Live counters update automatically. Total work may be unknown during discovery."
              }}
            </div>
          </div>
          <p v-if="activeRun.progress" aria-label="Unprocessed candidates">{{ activeRun.progress.remaining }} discovered candidates remain unprocessed · {{ activeRun.progress.attempted_candidates }} candidates attempted in this run · {{ activeRun.progress.cached_candidates || 0 }} reused from cache. Continuation preserves the saved order, reuses discovery data and skips completed validations.</p>
          <div v-if="activeRun.error" class="error" role="alert">
            {{ activeRun.error }}
          </div>
          <section v-if="quality.counts" class="card" aria-label="Contact availability and completeness">
            <p v-if="activeRun.assessments" aria-label="Assessment coverage">{{ activeRun.assessments.statuses.not_assessed_budget || 0 }} review candidates not assessed because of the website budget ·
              {{ activeRun.assessments.statuses.access_failed || 0 }} websites inaccessible · {{ activeRun.assessments.statuses.assessed || 0 }} accessed sites needing evidence review.
              Deferred candidates have no company-validation verdict.</p>
            <p v-if="activeRun.dataset.revalidated_by_run" class="field-note">These historical results have a newer evidence revalidation.
              <button @click="openRun({ id: activeRun.dataset.revalidated_by_run })">Open updated results</button>
            </p>
            <p v-if="activeRun.dataset.evidence_revalidation" class="field-note">Retained evidence revalidated from run {{ activeRun.dataset.evidence_revalidation.source_run }}. No websites were fetched in this pass; original source dates are preserved.</p>
            <h2>Published contact availability</h2>
            <p>{{ quality.qualified }} qualified companies · {{ quality.counts.usable_contact }} with usable published contact information.</p>
            <div class="counters">
                <div v-for="key in ['general_email', 'telephone', 'management_names', 'management_email', 'explicit_owners', 'owner_business_email', 'verified_service_categories']" :key="key">
                <strong>{{ quality.counts[key] || 0 }}</strong><span>{{ qualityLabels[key] }}</span>
              </div>
            </div>
            <section class="decision-maker-summary" aria-label="Decision-Maker availability">
              <h3>Decision-Maker availability</h3>
              <div class="decision-maker-metrics">
                <div v-for="(name, key) in executiveMetricLabels" :key="key">
                  <strong>{{ quality.counts[key] || 0 }}</strong><span>{{ name }}</span>
                </div>
              </div>
              <p class="field-note">Company counts use qualified companies as their denominator. Named decision-makers is a person count. A missing individual email does not affect company qualification.</p>
            </section>
            <details><summary>Extraction completeness — qualified companies only</summary>
              <div class="table-scroll"><table><thead><tr><th>Field</th><th>Available</th><th>Complete</th><th>Missing</th></tr></thead>
                <tbody><tr v-for="(name, key) in qualityLabels" :key="key"><td>{{ name }}</td><td>{{ quality.counts[key] || 0 }} / {{ quality.qualified }}</td>
                  <td>{{ quality.percentages[key] === null ? '—' : quality.percentages[key] + '%' }}</td><td>{{ quality.missing_percentages[key] === null ? '—' : quality.missing_percentages[key] + '%' }}</td>
                </tr></tbody></table></div>
            </details>
            <p class="field-note">Availability does not establish accuracy or email deliverability. Management does not establish ownership. Service categories require company-site evidence.</p>
          </section>
          <details v-if="activeRun.warnings.length" class="notice">
            <summary>{{ activeRun.warnings.length }} research warnings</summary>
            <p v-for="(w, i) in activeRun.warnings" :key="i">{{ w }}</p>
          </details>
          <div class="result-heading">
            <div>
              <h2>
                {{
                  outcome === "qualified"
                    ? "Best matching companies"
                    : outcome === "needs_review"
                      ? "Records needing review"
                      : "Excluded records"
                }}
              </h2>
              <p>
                Up to ten at a time · ranked by geography, profile, legal
                evidence, and evidence quality.
              </p>
            </div>
            <div class="segmented">
              <button
                v-for="[v, n] in [
                  ['qualified', 'Qualified'],
                  ['needs_review', 'Needs review'],
                  ['excluded', 'Excluded'],
                ]"
                :key="v"
                :class="{ active: outcome === v }"
                @click="outcome = v!"
              >
                {{ n }}
              </button>
            </div>
          </div>
          <div class="contact-filter">
            <label>Contact coverage<select v-model="contactFilter" :disabled="busy">
              <option value="all">All companies</option>
              <option value="attributed_email">Has publicly attributed individual work email</option>
              <option value="ceo_director">Has CEO or managing director</option>
              <option value="senior_management">Has other senior-management contacts</option><option value="decision_makers">Has any identified decision-maker</option><option value="executive_leadership">Has P1 executive leadership</option><option value="department_leadership">Has P2 department leadership</option><option value="relevant_manager">Has P3 managers / specialists</option><option value="profile_relevant">Has profile-relevant decision-makers</option>
            </select></label>
            <p class="field-note">This filters the ten-result preview. Run totals and the full workbook cover all qualified companies.</p>
          </div>
          <div class="results-grid">
            <button
              v-for="r in results"
              :key="r.id"
              class="company-card card"
              @click="openCompany(r)"
            >
              <div class="company-top">
                <span class="company-initial">{{
                  (r.data.legal_name || r.data.trading_name || "?").slice(0, 1)
                }}</span
                ><span class="badge" :class="r.outcome">{{
                  label(r.outcome)
                }}</span
                ><span class="external-arrow">↗</span>
              </div>
              <h3>
                {{
                  r.data.legal_name || r.data.trading_name || "Unknown company"
                }}
              </h3>
              <p>{{ r.data.website || "No website supplied" }}</p>
              <small>Discovery: {{ provenance(r.data) }}</small>
              <p v-if="r.data.assessment" class="field-note">{{ r.data.assessment.label }}</p>
              <div class="company-tags">
                <span>{{ r.data.legal_form || "Legal form unknown" }}</span
                ><span v-for="p in r.data.profiles" :key="p">{{ p }}</span>
              </div>
              <div class="evidence-count">
                {{ r.data.evidence.length }} evidence references ·
                {{ date(r.data.collected)
                }}{{ r.data.cache_reused ? " · reused" : "" }}
              </div>
              <ul v-if="r.data.reasons.length" class="review-reasons" aria-label="Classification reasons">
                <li v-for="reason in r.data.reasons" :key="reason">{{ reason }}</li>
                <li v-for="(conflict, index) in r.data.conflicts || []" :key="'conflict-' + index">Source conflict: {{ conflict.context || conflict.field }}</li>
              </ul>
              <div v-else class="rank-reasons">{{ r.data.ranking_reasons.join(" · ") }}</div>
            </button>
          </div>
          <div v-if="!results.length" class="empty card">
            <span>⌕</span>
            <h2>
              {{
                isActive
                  ? "Research is underway."
                  : contactFilter !== 'all' ? 'No records match this contact filter.' : "No " + label(outcome) + " records in this run."
              }}
            </h2>
            <p>
              {{
                isActive
                  ? "Candidates appear here as their website evidence is collected."
                  : "Review the warnings and other outcome tabs. Incomplete source coverage and missing evidence can limit results."
              }}
            </p>
          </div>
          <div class="pagination">
            <button
              class="secondary"
              :disabled="offset === 0 || busy"
              @click="
                offset -= 10;
                action(loadResults);
              "
            >
              ← Previous</button
            ><span>{{ results.length ? `Records ${offset + 1}–${offset + results.length}` : 'No preview records' }}</span
            ><button
              class="secondary"
              :disabled="results.length < 10 || busy"
              @click="
                offset += 10;
                action(loadResults);
              "
            >
              Next →
            </button>
          </div>
          <div class="download-panel card">
            <div>
              <h2>Your complete research workbook.</h2>
              <p>
                All qualifying companies and their named decision-makers, field evidence, run details
                and source notices. The preview contact filter does not restrict this workbook.{{
                  activeRun.config.include_review
                    ? " Includes a separate review worksheet."
                    : ""
                }}
              </p>
              <small
                >Collected snapshot dates stay fixed. Current manual annotations
                are shown separately in the app.</small
              >
            </div>
            <button
              class="primary"
              :disabled="isActive || busy"
              @click="download"
            >
              ↓ Download all qualifying results (.xlsx)
            </button>
          </div>
          <details class="card config-details">
            <summary>Candidate discovery and crawl decisions</summary>
            <p>Discovered includes deferred candidates. Missing sites and source-cap omissions remain in the counts and source metrics. Results classify processed company records only.</p>
            <button @click="loadCandidateAudit(false)">{{ auditLoaded ? 'Refresh candidate decisions' : 'Load candidate decisions' }}</button>
            <div v-if="auditLoaded" class="table-scroll">
              <table><thead><tr><th>Candidate / contributing records</th><th>Website</th><th>Priority clues</th><th>Processing decision</th></tr></thead>
                <tbody><tr v-for="c in candidateAudit" :key="c.source_id">
                  <td>{{ c.name || 'Unknown name' }}<small>Queue {{ c.queue_order ?? 'legacy' }} · {{ c.source_ids.join(' · ') }}</small></td>
                  <td>{{ c.websites.join(', ') || 'No website supplied' }}</td>
                  <td>{{ c.priority?.score ?? '—' }}<small>{{ c.priority?.matched_keywords?.join(', ') }} {{ c.priority?.cache_collected ? '· prior collected facts available' : '' }}</small></td>
                  <td>{{ label(c.processing_decision) }}<small>{{ label(c.status) }} · {{ c.crawl?.errors?.join('; ') }}</small></td>
                </tr></tbody>
              </table>
            </div>
            <button v-if="auditMore" @click="loadCandidateAudit(true)">Load more candidates</button>
          </details>
          <details class="card config-details">
            <summary>Exact run configuration and resource usage</summary>
            <pre>{{
              JSON.stringify(
                {
                  config: activeRun.config,
                  datasets: activeRun.dataset,
                  counters: activeRun.counters,
                },
                null,
                2,
              )
            }}</pre>
          </details>
        </template>
        <template v-if="view === 'profiles'"
          ><div class="page-heading">
            <div>
              <div class="eyebrow">REUSABLE RESEARCH RULES</div>
              <h1>A profile for every focus.</h1>
              <p>
                German and English keywords, exclusions, and official taxonomy
                mappings.
              </p>
            </div>
            <button class="primary" @click="editProfile(null)">
              ＋ Add profile
            </button>
          </div>
          <div class="profile-cards">
            <section v-for="p in profiles" :key="p.id" class="card">
              <div class="profile-card-head">
                <h2>{{ p.name }}</h2>
                <button class="text-button" @click="editProfile(p)">
                  Edit ↗
                </button>
              </div>
              <p v-if="isValidationProfile(p)" class="validation-label">Saved validation profile · retained with its existing rules</p>
              <p>{{ profileScope(p) }}</p>
              <span class="eyebrow">INCLUSION KEYWORDS</span>
              <div class="chips static">
                <span v-for="k in p.keywords" :key="k">{{ k }}</span>
              </div>
              <p>
                <strong>Exclusions:</strong>
                {{ p.exclusions.join(", ") || "None" }}
              </p>
              <strong class="eyebrow">SEARCHED DISCOVERY CATEGORIES</strong>
              <ul class="profile-categories" aria-label="Searched discovery categories">
                <li v-for="key in p.taxonomy" :key="key">{{ categoryLabel(key) }} <code>{{ key }}</code></li>
              </ul>
              <button class="danger-link" @click="removeProfile(p)">
                Delete profile
              </button>
            </section>
          </div></template
        >
        <OutreachWorkspace v-if="view === 'outreach'" :request="api" />
        <footer>
          CompanyScout <span>·</span> Public evidence, with its limits visible.
          <a
            href="https://docs.overturemaps.org/attribution/"
            target="_blank"
            rel="noopener"
            >Overture attribution ↗</a
          >
          <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors · ODbL ↗</a>
          <a href="https://www.bkg.bund.de" target="_blank" rel="noopener"
            >© BKG</a
          >
          <a
            href="https://www.govdata.de/dl-de/by-2-0"
            target="_blank"
            rel="noopener"
            >dl-de/by-2-0</a
          >
        </footer>
      </div>
    </main>
    <div v-if="detail" class="modal-backdrop" @click.self="detail = null">
      <section
        class="modal company-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Company evidence"
        tabindex="-1"
        @keydown.esc="detail = null"
      >
        <button
          class="modal-close"
          aria-label="Close company detail"
          @click="detail = null"
        >
          ×
        </button>
        <div class="eyebrow">COMPANY RESEARCH RECORD</div>
        <h1>
          {{
            detail.data.legal_name ||
            detail.data.trading_name ||
            "Unknown company"
          }}
        </h1>
        <p class="muted">
          Collected {{ date(detail.data.collected) }} ·
          {{ label(detail.data.outcome) }} ·
          {{ label(detail.data.registration_status) }}
        </p>
        <div class="segmented">
          <button
            v-for="[v, n] in [
              ['facts', 'Company & contacts'],
              ['decision_makers', 'Decision-Makers'],
              ['evidence', 'Sources & evidence'],
              ['review', 'Manual registry check'],
            ]"
            :key="v"
            :class="{ active: detailTab === v }"
            @click="detailTab = v!"
          >
            {{ n }}
          </button>
        </div>
        <template v-if="detailTab === 'facts'"
          ><div v-if="detail.data.reasons.length" class="notice">
            <strong>Why this record needs attention</strong>
            <ul aria-label="Classification reasons"><li v-for="reason in detail.data.reasons" :key="reason">{{ reason }}</li></ul>
          </div>
          <details v-if="detail.data.crawl?.page_manifest?.length || detail.data.crawl?.errors?.length" class="notice">
            <summary>Crawl outcome and visited pages</summary>
            <p v-for="message in detail.data.crawl.errors" :key="message">{{ message }}</p>
            <p v-for="page in detail.data.crawl.page_manifest" :key="page.url">{{ page.kind }} · {{ page.url }}</p>
          </details>
          <dl class="facts">
            <template
              v-for="[k, n] in [
                ['legal_form', 'Legal form'],
                ['registered_address', 'Registered address'],
                ['services', 'Services / specialities'],
                ['service_areas', 'Explicitly stated service areas'],
                ['register_court', 'Register court'],
                ['register_type', 'Register type'],
                ['register_number', 'Register number'],
              ]"
              :key="k"
              ><dt>{{ n }}</dt>
              <dd>
                {{
                  Array.isArray(detail.data[k!])
                    ? detail.data[k!].join(", ") || "Unknown"
                    : detail.data[k!] || "Unknown"
                }}
              </dd></template
            >
            <dt>Website</dt>
            <dd>
              <a
                v-if="detail.data.website && safeLink(detail.data.website)"
                :href="detail.data.website"
                target="_blank"
                rel="noopener noreferrer"
                >{{ detail.data.website }} ↗</a
              ><span v-else>Unknown</span>
            </dd>
            <dt>Office locations</dt>
            <dd v-for="l in detail.data.locations" :key="l.source_id">
              {{ l.kind }} ·
              {{
                l.addresses
                  ?.map((a: Row) =>
                    [a.freeform, a.postcode, a.locality]
                      .filter(Boolean)
                      .join(", "),
                  )
                  .join("; ") || l.address || [l.street, l.postcode, l.locality, l.region].filter(Boolean).join(", ") || l.coordinates?.join(", ")
              }}
            </dd>
          </dl>
          <section aria-label="Company contacts">
            <h2>Company contacts</h2>
            <div v-for="c in companyContacts" :key="c.kind + '-' + c.value" class="contact-row">
              <span>{{ c.kind }} · {{ c.value }}</span>
              <button class="danger-link" @click="suppress(c.value)">Suppress contact</button>
            </div>
            <p v-if="!companyContacts.length" class="muted">No published company contact collected.</p>
          </section>
          <section v-if="unconfirmedContacts.length" aria-label="Other published contacts (attribution unconfirmed)">
            <h2>Other published contacts (attribution unconfirmed)</h2>
            <p class="field-note">These published values remain available for manual review. Association with the company or a specific person is not established here.</p>
            <div v-for="c in unconfirmedContacts" :key="c.kind + '-' + c.value" class="contact-row">
              <span>{{ c.kind }} · {{ c.value }}</span>
              <button class="danger-link" @click="suppress(c.value)">Suppress contact</button>
            </div>
          </section>
          <h2>People & organisation roles</h2>
          <div v-for="(r, i) in detail.data.roles" :key="i" class="role-row">
            <strong>{{ r.name }}</strong
            ><span>{{ r.title }} · {{ r.entity_type }}</span>
            <div v-if="r.entity_type !== 'person' && r.email">
              {{ r.email }}
              <button class="danger-link" @click="suppress(r.email)">
                Suppress
              </button>
            </div>
            <div v-if="r.entity_type !== 'person' && r.phone">
              {{ r.phone }}
              <button class="danger-link" @click="suppress(r.phone)">
                Suppress
              </button>
            </div>
          </div>
          <p v-if="!detail.data.roles.length" class="muted">
            No explicit management or ownership roles established. Unknown is
            not inferred.
          </p>
          <p v-else class="field-note">Individual work contacts and their attribution evidence are shown in Decision-Makers.</p>
          <details v-if="detail.data.conflicts.length" class="notice">
            <summary>Conflicting source values</summary>
            <pre>{{ detail.data.conflicts }}</pre>
          </details>
          <div class="remove-section">
            <button class="danger-link" @click="suppress()">
              Remove & suppress company from all stored results</button
            ><small
              >Server-held exports are invalidated. Previously downloaded copies
              cannot be revoked.</small
            >
          </div></template
        >
        <section v-if="detailTab === 'decision_makers'" aria-label="Named decision-makers">
          <h2>Decision-Makers</h2>
          <p class="field-note">Exact published roles and individually attributable work contacts. General company addresses stay in Company &amp; contacts. Published attribution does not establish mailbox deliverability.</p>
          <div class="decision-role-filters"><label>Decision-maker role<select v-model="decisionRoleScope"><option value="all">All published roles</option><option value="decision_makers">All decision-makers</option><option value="executive_leadership">P1 · Executive leadership</option><option value="department_leadership">P2 · Department heads / directors</option><option value="relevant_manager">P3 · Managers / specialists</option></select></label><label>Business-profile relevance<select v-model="decisionRelevanceScope"><option value="all">All relevance levels</option><option value="matched">Matches selected company profile</option><option value="global">Global executive leadership</option><option value="not_relevant">Outside selected profile</option><option value="unknown">Unknown / insufficient role evidence</option></select></label></div>
          <p class="field-note">{{ visibleDecisionMakers.length }} of {{ decisionMakers.length }} published people. Normalization and relevance do not change their actual published positions or company qualification.</p>
          <article v-for="(person, index) in visibleDecisionMakers" :key="person.person_id || person.name + '-' + index" class="decision-maker-card">
            <div class="decision-maker-heading">
              <div><h3>{{ person.name }}</h3><p>{{ publishedTitles(person) }}</p></div>
              <span class="contact-classification" :class="{ attributed: !!individualEmail(person), uncertain: !individualEmail(person) }">{{ personClassification(person) }}</span>
            </div>
            <dl class="facts decision-maker-facts">
              <dt>Published-role classification</dt><dd>{{ label(person.category) || 'Unknown' }}</dd>
              <dt>Normalized role</dt><dd>{{ person.normalized_roles?.length ? person.normalized_roles.map((role: string) => label(role)).join(' · ') : 'Unknown' }}</dd>
              <dt>Role category / priority</dt><dd>{{ label(person.role_category) || 'Unknown' }} · {{ person.priority || 'Unknown' }}</dd>
              <dt>Business-profile relevance</dt><dd>{{ label(person.business_profile_relevance?.status) || 'Unknown' }}<template v-if="person.business_profile_relevance?.profiles?.length"> · {{ person.business_profile_relevance.profiles.map((profile: any) => typeof profile === 'string' ? profile : profile.name).join(' · ') }}</template><p v-for="(reason, reasonIndex) in person.business_profile_relevance?.reasons || []" :key="reasonIndex" class="field-note">{{ reason }}</p></dd>
              <dt>Individual work email</dt><dd>
                <template v-if="individualEmail(person)">{{ individualEmail(person) }} <button class="danger-link" @click="suppress(individualEmail(person)!)">Suppress email</button></template>
                <span v-else>{{ person.email_classification === 'needs_verification' ? 'Attribution needs verification' : 'Not found' }}</span>
              </dd>
              <dt>Individual telephone</dt><dd>
                <template v-if="person.phone">{{ person.phone }} <button class="danger-link" @click="suppress(person.phone)">Suppress telephone</button></template>
                <span v-else>Not found</span>
              </dd>
              <dt>Professional profile</dt><dd><a v-if="safeLink(person.profile_url)" :href="person.profile_url" target="_blank" rel="noopener noreferrer">{{ person.profile_url }} ↗</a><span v-else>Not found</span></dd>
              <dt>Collected</dt><dd>{{ date(person.collected) }}</dd>
            </dl>
            <div class="decision-maker-sources" aria-label="Person and contact sources">
              <template v-for="[field, name] in personSources(person)" :key="field">
                <a v-if="safeLink(person[field!])" :href="person[field!]" target="_blank" rel="noopener noreferrer">{{ name }} ↗</a>
                <span v-else>{{ name }}: {{ person[field!] }}</span>
              </template>
            </div>
            <blockquote v-if="person.context" class="decision-maker-context">{{ person.context }}</blockquote>
            <details v-if="person.evidence?.length" class="decision-maker-proof"><summary>Supporting contact evidence</summary>
              <div v-for="(proof, proofIndex) in person.evidence" :key="proofIndex" class="evidence">
                <strong>{{ label(proof.field) }}</strong><small>{{ date(proof.retrieved || proof.collected) }} · {{ label(proof.classification || proof.method) }}</small>
                <blockquote v-if="proof.context">{{ proof.context }}</blockquote>
                <a v-if="safeLink(proof.url)" :href="proof.url" target="_blank" rel="noopener noreferrer">{{ proof.url }} ↗</a>
              </div>
            </details>
            <ul v-if="person.conflicts?.length" class="review-reasons" aria-label="Contact attribution conflicts"><li v-for="(conflict, conflictIndex) in person.conflicts" :key="conflictIndex">{{ conflict.context || conflict.reason || conflict.field || conflict }}</li></ul>
          </article>
          <p v-if="!visibleDecisionMakers.length" class="muted">No named people match these role and relevance filters. Other retained contacts remain available in All published roles.</p>
        </section>
        <template v-if="detailTab === 'evidence'"
          ><p class="field-note">
            Supporting snippets are collected source statements. They do not
            independently verify official registration.
          </p>
          <article
            v-for="(e, i) in detail.data.evidence"
            :key="i"
            class="evidence"
          >
            <div>
              <strong>{{ label(e.field) }}</strong
              ><small>{{ e.method }} · {{ date(e.retrieved) }}</small>
            </div>
            <blockquote>{{ e.context }}</blockquote>
            <a
              v-if="safeLink(e.url)"
              :href="e.url"
              target="_blank"
              rel="noopener noreferrer"
              >{{ e.url }} ↗</a
            ><code v-else>{{ e.url }}</code>
          </article></template
        >
        <template v-if="detailTab === 'review'"
          ><div class="notice">
            Official verification is a manual workflow. Record the specific
            claim checked; viewing one record does not verify every field.
          </div>
          <p v-if="detail.current_evidence_conflict" class="error">
            Later or conflicting identity evidence needs review. Earlier audit
            entries are retained.
          </p>
          <a
            class="secondary link-button"
            :href="detail.register_url"
            target="_blank"
            rel="noopener noreferrer"
            >Open official register ↗</a
          >
          <div class="copy-grid">
            <button
              v-for="[k, n] in [
                ['legal_name', 'Legal name'],
                ['register_court', 'Court'],
                ['register_type', 'Type'],
                ['register_number', 'Number'],
              ]"
              :key="k"
              class="secondary"
              :disabled="!detail.data[k!]"
              @click="copy(detail.data[k!])"
            >
              Copy {{ n }} ⧉
            </button>
          </div>
          <form @submit.prevent="saveCheck">
            <div class="form-grid">
              <label
                >Claim checked<select v-model="review.claim">
                  <option>identity/registration</option>
                  <option>status</option>
                  <option>management</option>
                </select></label
              ><label
                >Result<select v-model="review.state">
                  <option value="manually_verified">Manually verified</option>
                  <option value="conflicting">Conflicting</option>
                </select></label
              >
            </div>
            <label
              >Official source URL or document reference<input
                v-model="review.reference"
                required
                minlength="5"
                maxlength="500" /></label
            ><label
              >What did you check?<textarea
                v-model="review.notes"
                required
                minlength="3"
                maxlength="2000"
                rows="3"
              /></label
            ><button class="primary" :disabled="busy">
              Record manual check
            </button>
          </form>
          <h2>Verification audit history</h2>
          <article
            v-for="c in detail.current_checks"
            :key="c.id"
            class="evidence"
          >
            <strong>{{ c.claim }} · {{ label(c.state) }}</strong>
            <p>{{ c.notes }}</p>
            <p>{{ c.reference }}</p>
            <small
              >{{ c.actor }} · {{ date(c.created) }} · Separate from collection
              date</small
            >
          </article>
          <p v-if="!detail.current_checks.length" class="muted">
            No manual registry checks performed.
          </p></template
        >
      </section>
    </div>
    <div
      v-if="profileEdit"
      class="modal-backdrop"
      @click.self="profileEdit = null"
    >
      <form
        class="modal profile-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Edit business profile"
        @submit.prevent="saveProfile"
        @keydown.esc="profileEdit = null"
      >
        <button
          class="modal-close"
          type="button"
          aria-label="Close profile editor"
          @click="profileEdit = null"
        >
          ×
        </button>
        <div class="eyebrow">BUSINESS PROFILE</div>
        <h1>{{ profileEdit.id ? "Edit profile" : "Create a profile" }}</h1>
        <label
          >Name<input
            v-model="profileForm.name"
            required
            maxlength="140" /></label
        ><label
          >Inclusion keywords (one per line, German / English)<textarea
            v-model="profileForm.keywords"
            required
            rows="4"
          /></label
        ><label
          >Exclusions (one per line)<textarea
            v-model="profileForm.exclusions"
            rows="2"
          /></label
        ><label
          >Exact Overture taxonomy keys (one per line)<textarea
            v-model="profileForm.taxonomy"
            required
            rows="3"
          /></label
        ><button
          class="text-button"
          type="button"
          @click="
            action(async () => {
              taxonomyInfo = await api('/taxonomy');
            })
          "
        >
          Load validated taxonomy keys ↗
        </button>
        <details v-if="taxonomyInfo">
          <summary>
            {{ taxonomyInfo.keys.length }} official taxonomy keys
          </summary>
          <pre class="taxonomy-list">{{ taxonomyInfo.keys.join("\n") }}</pre>
        </details>
        <p class="field-note">
          These categories define discovery coverage. Overture matches primary, alternate or hierarchy categories; selected categories are combined with OR. Inclusion keywords are checked against website evidence after discovery and do not widen the category query. Exclusions override positive matches.
        </p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <button class="primary" :disabled="busy">
          {{ busy ? "Validating…" : "Save profile" }}
        </button>
      </form>
    </div>
  </div>
</template>
