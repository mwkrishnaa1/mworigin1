import { useState } from 'react'
import { ErrorNote, PageLoader, StatusBadge } from '../../components/ui'
import { api } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import { formatINR, titleCase } from '../../lib/format'
import type { AppListing, DeveloperTestStore, DeveloperTestStoreLog } from '../../lib/types'
import { useApi } from '../../lib/useApi'

const SCOPES = [
  'catalogue:read', 'catalogue:write', 'orders:read', 'orders:write',
  'enquiries:read', 'enquiries:write', 'profile:read', 'customers:read',
  'customers:write', 'reviews:read', 'reviews:write', 'trust:read',
  'trust:write', 'webhooks:manage',
]
const CATEGORIES = [
  'customer-acquisition', 'marketing-communication', 'catalogue-variants',
  'cart-checkout', 'payments', 'shipping-logistics', 'customer-crm',
  'loyalty-referrals', 'b2b-enquiries-quotations', 'product-authenticity',
  'order-verification', 'warranty-after-sales', 'analytics-reporting',
]
const SELLER_TYPES = [
  'retail_shop', 'wholesale_supplier', 'manufacturer', 'distributor',
  'artisan', 'service_provider', 'brand', 'online_seller',
]
const SLOTS = ['storefront_header', 'product_page', 'checkout', 'account', 'order', 'admin']

interface AppForm {
  name: string
  tagline: string
  description: string
  category: string
  website_url: string
  scopes: string[]
  app_type: string
  pricing_model: string
  price_paise: number
  trial_days: number
  version: string
  extension_slots: string[]
  seller_types: string[]
  sales_modes: string[]
  requires_website: boolean
  requires_orders: boolean
  benefits: string
  docs_url: string
  support_email: string
}

const EMPTY: AppForm = {
  name: '', tagline: '', description: '', category: 'customer-acquisition',
  website_url: '', scopes: [], app_type: 'storefront', pricing_model: 'free',
  price_paise: 0, trial_days: 0, version: '1.0.0', extension_slots: [],
  seller_types: [], sales_modes: [], requires_website: true, requires_orders: false,
  benefits: '', docs_url: '', support_email: '',
}

export default function DeveloperApps() {
  const { user, refresh } = useAuth()
  const { data, loading, error, reload } = useApi<AppListing[]>('/developer/apps', [user?.developer_enabled, user?.role])
  const [form, setForm] = useState<AppForm>(EMPTY)
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState<string | null>(null)
  const [clientSecret, setClientSecret] = useState('')

  function resetForm() {
    setForm(EMPTY)
    setEditing(null)
  }

  function startEdit(app: AppListing) {
    setEditing(app.id)
    setForm({
      name: app.name,
      tagline: app.tagline,
      description: app.description,
      category: app.category || 'customer-acquisition',
      website_url: app.website_url,
      scopes: app.scopes,
      app_type: app.app_type || 'storefront',
      pricing_model: app.pricing_model || 'free',
      price_paise: app.price_paise ?? 0,
      trial_days: app.trial_days ?? 0,
      version: app.version || '1.0.0',
      extension_slots: app.extension_slots ?? [],
      seller_types: app.compatibility?.seller_types ?? [],
      sales_modes: app.compatibility?.sales_modes ?? [],
      requires_website: app.compatibility?.requires_website ?? true,
      requires_orders: app.compatibility?.requires_orders ?? false,
      benefits: (app.benefits ?? []).join('\n'),
      docs_url: app.docs_url,
      support_email: app.support_email,
    })
  }

  function toggle(field: 'scopes' | 'extension_slots' | 'seller_types' | 'sales_modes', value: string) {
    setForm((current) => ({
      ...current,
      [field]: current[field].includes(value)
        ? current[field].filter((item) => item !== value)
        : [...current[field], value],
    }))
  }

  async function enable() {
    try {
      await api.post('/developer/enable')
      await refresh()
      setMessage('Developer access enabled.')
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not enable developer access')
    }
  }

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setActionError('')
    const wasEditing = editing !== null
    const payload = {
      ...form,
      benefits: form.benefits.split('\n').map((line) => line.trim()).filter(Boolean),
      compatibility: {
        seller_types: form.seller_types,
        sales_modes: form.sales_modes,
        requires_website: form.requires_website,
        requires_orders: form.requires_orders,
      },
    }
    try {
      if (editing) await api.patch(`/developer/apps/${editing}`, payload)
      else await api.post('/developer/apps', payload)
      resetForm()
      await reload()
      setMessage(wasEditing ? 'App updated.' : 'Draft app created. Submit it for review when ready.')
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not save app')
    } finally {
      setBusy(false)
    }
  }

  async function submitApp(app: AppListing) {
    try {
      await api.post(`/developer/apps/${app.id}/submit`)
      await reload()
      setMessage('App submitted for review.')
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not submit app')
    }
  }

  async function createOAuth(app: AppListing) {
    const redirect = prompt('Redirect URI (https://…)')
    if (!redirect) return
    try {
      const result = await api.post<{ client_id: string; client_secret: string }>(`/developer/apps/${app.id}/oauth-clients`, {
        redirect_uris: [redirect],
        scopes: app.scopes,
      })
      setClientSecret(`client_id: ${result.client_id}\nclient_secret: ${result.client_secret}`)
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not create OAuth client')
    }
  }

  if (loading) return <PageLoader />
  const isDeveloper = Boolean(user?.developer_enabled || user?.role === 'developer' || user?.role === 'admin')

  return (
    <>
      <div className="page-head">
        <div><h1>My apps</h1><p>Publish apps with explicit scopes, slots and a clear compatibility contract.</p></div>
        {!isDeveloper ? <button className="btn btn-primary" onClick={() => void enable()}>Enable developer access</button> : null}
      </div>
      <ErrorNote message={error || actionError} />
      {message ? <div className="alert alert-success mb-2">{message}</div> : null}
      {clientSecret ? (
        <div className="alert alert-info mb-2"><pre style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{clientSecret}</pre>Save the secret now. It is shown once.</div>
      ) : null}

      {isDeveloper ? (
        <div className="split">
          <div className="stack">
            {(data ?? []).map((app) => (
              <div className="card" key={app.id}>
                <div className="row-between">
                  <div>
                    <div className="row"><strong>{app.name}</strong><StatusBadge status={app.status} /><span className="badge">{app.execution_mode === 'external' ? 'external app' : 'native app'}</span>{app.is_builtin ? <span className="badge badge-teal">built-in</span> : null}</div>
                    <div className="small muted">{app.tagline || app.category} · {app.install_count} installs · v{app.version}</div>
                  </div>
                  <div className="row">
                    {['draft', 'rejected'].includes(app.status) ? (
                      <>
                        <button className="btn btn-ghost btn-sm" onClick={() => startEdit(app)}>Edit</button>
                        <button className="btn btn-primary btn-sm" onClick={() => void submitApp(app)}>Submit for review</button>
                      </>
                    ) : null}
                    {app.status === 'approved' ? (
                      <button className="btn btn-ghost btn-sm" onClick={() => void createOAuth(app)}>Create OAuth client</button>
                    ) : null}
                  </div>
                </div>
                <div className="row mt-2" style={{ gap: '0.4rem', flexWrap: 'wrap' }}>
                  <span className="badge">{app.pricing_model === 'free' ? 'Free' : app.pricing_model === 'monthly' ? `${formatINR(app.price_paise)}/mo` : titleCase(app.pricing_model)}</span>
                  {app.extension_slots.map((slot) => <span className="badge" key={slot}>{slot.replace(/_/g, ' ')}</span>)}
                </div>
                <div className="tag-list mt-2">
                  {app.scopes.map((scope) => <span className="badge" key={scope}>{scope}</span>)}
                </div>
              </div>
            ))}
            {(data ?? []).length === 0 ? <div className="empty"><strong>No apps yet</strong>Create a draft app to begin.</div> : null}
          </div>
          <form className="card stack" onSubmit={create}>
            <h3>{editing ? 'Edit app' : 'New app'}</h3>
            <div className="field"><label>Name</label><input required value={form.name} onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))} /></div>
            <div className="field"><label>Tagline</label><input value={form.tagline} onChange={(event) => setForm((current) => ({ ...current, tagline: event.target.value }))} /></div>
            <div className="field"><label>Category</label>
              <select value={form.category} onChange={(event) => setForm((current) => ({ ...current, category: event.target.value }))}>
                {CATEGORIES.map((value) => <option key={value} value={value}>{titleCase(value)}</option>)}
              </select>
            </div>
            <div className="field"><label>App type</label>
              <select value={form.app_type} onChange={(event) => setForm((current) => ({ ...current, app_type: event.target.value }))}>
                {['storefront', 'checkout', 'dashboard', 'integration'].map((value) => <option key={value} value={value}>{titleCase(value)}</option>)}
              </select>
            </div>
            <div className="field"><label>Website</label><input placeholder="https://" value={form.website_url} onChange={(event) => setForm((current) => ({ ...current, website_url: event.target.value }))} /></div>
            <div className="field"><label>Description</label><textarea value={form.description} onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))} /></div>
            <div className="grid-2">
              <div className="field"><label>Pricing</label>
                <select value={form.pricing_model} onChange={(event) => setForm((current) => ({ ...current, pricing_model: event.target.value }))}>
                  {['free', 'one_time', 'monthly', 'usage', 'commission'].map((value) => <option key={value} value={value}>{titleCase(value)}</option>)}
                </select>
              </div>
              <div className="field"><label>Price (paise)</label><input type="number" min={0} value={form.price_paise} onChange={(event) => setForm((current) => ({ ...current, price_paise: Number(event.target.value) }))} /></div>
            </div>
            <div className="grid-2">
              <div className="field"><label>Version</label><input value={form.version} onChange={(event) => setForm((current) => ({ ...current, version: event.target.value }))} /></div>
              <div className="field"><label>Trial days</label><input type="number" min={0} value={form.trial_days} onChange={(event) => setForm((current) => ({ ...current, trial_days: Number(event.target.value) }))} /></div>
            </div>
            <div className="field">
              <label>Storefront slots</label>
              <div className="row" style={{ gap: '0.35rem', flexWrap: 'wrap' }}>
                {SLOTS.map((slot) => (
                  <button type="button" key={slot} className={`app-chip ${form.extension_slots.includes(slot) ? 'active' : ''}`} onClick={() => toggle('extension_slots', slot)}>{slot.replace(/_/g, ' ')}</button>
                ))}
              </div>
            </div>
            <div className="field">
              <label>Compatible seller types</label>
              <div className="row" style={{ gap: '0.35rem', flexWrap: 'wrap' }}>
                {SELLER_TYPES.map((value) => (
                  <button type="button" key={value} className={`app-chip ${form.seller_types.includes(value) ? 'active' : ''}`} onClick={() => toggle('seller_types', value)}>{titleCase(value)}</button>
                ))}
              </div>
              <span className="small muted">Leave empty to support every seller type.</span>
            </div>
            <div className="field">
              <label>Selling model</label>
              <div className="row" style={{ gap: '0.35rem' }}>
                {['retail', 'wholesale'].map((value) => (
                  <button type="button" key={value} className={`app-chip ${form.sales_modes.includes(value) ? 'active' : ''}`} onClick={() => toggle('sales_modes', value)}>{titleCase(value)}</button>
                ))}
              </div>
            </div>
            <div className="row">
              <label className="checkbox"><input type="checkbox" checked={form.requires_website} onChange={(event) => setForm((current) => ({ ...current, requires_website: event.target.checked }))} /> Requires website</label>
              <label className="checkbox"><input type="checkbox" checked={form.requires_orders} onChange={(event) => setForm((current) => ({ ...current, requires_orders: event.target.checked }))} /> Requires orders</label>
            </div>
            <div className="field"><label>Benefits (one per line)</label><textarea rows={3} value={form.benefits} onChange={(event) => setForm((current) => ({ ...current, benefits: event.target.value }))} /></div>
            <div className="field"><label>Docs URL</label><input value={form.docs_url} onChange={(event) => setForm((current) => ({ ...current, docs_url: event.target.value }))} /></div>
            <div className="field"><label>Support email</label><input type="email" value={form.support_email} onChange={(event) => setForm((current) => ({ ...current, support_email: event.target.value }))} /></div>
            <div className="field">
              <label>Scopes</label>
              <div className="stack" style={{ gap: '0.3rem' }}>
                {SCOPES.map((scope) => (
                  <label className="checkbox" key={scope}>
                    <input type="checkbox" checked={form.scopes.includes(scope)} onChange={() => toggle('scopes', scope)} />
                    {scope}
                  </label>
                ))}
              </div>
            </div>
            <div className="row">
              <button className="btn btn-primary" disabled={busy} type="submit">{busy ? 'Saving…' : editing ? 'Save changes' : 'Create draft'}</button>
              {editing ? <button className="btn btn-ghost" type="button" onClick={resetForm}>Cancel</button> : null}
            </div>
            <p className="small muted">New apps are external integrations. Third-party code is not run on Mworigin.</p>
          </form>
        </div>
      ) : (
        <div className="empty"><strong>Developer access required</strong>Enable developer access to create apps.</div>
      )}
      {isDeveloper ? <TestStores apps={data ?? []} /> : null}
    </>
  )
}

function TestStores({ apps }: { apps: AppListing[] }) {
  const { data: stores, error, reload } = useApi<DeveloperTestStore[]>('/developer/test-stores')
  const [appId, setAppId] = useState('')
  const [storeName, setStoreName] = useState('My test store')
  const [credential, setCredential] = useState('')
  const [logs, setLogs] = useState<Record<string, DeveloperTestStoreLog[]>>({})
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)
  const availableApps = apps.filter((app) => !app.is_builtin)

  async function createStore(event: React.FormEvent) {
    event.preventDefault()
    if (!appId) return
    setBusy(true)
    setActionError('')
    try {
      const result = await api.post<{ store: DeveloperTestStore; test_credential: string }>('/developer/test-stores', {
        app_id: appId,
        name: storeName,
      })
      setCredential(result.test_credential)
      setMessage('Test store created. Copy the credential now; it is only shown once.')
      await reload()
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not create test store')
    } finally {
      setBusy(false)
    }
  }

  async function runStoreAction(store: DeveloperTestStore, action: 'reset' | 'suspend' | 'resume' | 'delete') {
    if (action === 'delete' && !window.confirm(`Delete ${store.name} and its test logs?`)) return
    setActionError('')
    setCredential('')
    try {
      if (action === 'delete') {
        await api.del(`/developer/test-stores/${store.id}`)
      } else {
        const result = await api.post<DeveloperTestStore | { store: DeveloperTestStore; test_credential: string }>(
          `/developer/test-stores/${store.id}/${action}`,
        )
        if ('test_credential' in result) {
          setCredential(result.test_credential)
          setMessage('Test store reset. Copy the rotated credential now; it is only shown once.')
        }
      }
      await reload()
    } catch (err) {
      setActionError(err instanceof Error ? err.message : `Could not ${action} test store`)
    }
  }

  async function showLogs(store: DeveloperTestStore) {
    try {
      const rows = await api.get<DeveloperTestStoreLog[]>(`/developer/test-stores/${store.id}/logs`)
      setLogs((current) => ({ ...current, [store.id]: rows }))
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not load test logs')
    }
  }

  return (
    <section className="section stack">
      <div className="page-head">
        <div><h2>Developer Test Stores</h2><p>Isolated synthetic data only. Test-store records never enter marketplace tables.</p></div>
      </div>
      <ErrorNote message={error || actionError} />
      {message ? <div className="alert alert-success">{message}</div> : null}
      {credential ? <div className="alert alert-info"><strong>Test credential (shown once)</strong><pre>{credential}</pre></div> : null}
      <form className="card row" onSubmit={(event) => void createStore(event)}>
        <div className="field">
          <label htmlFor="test-store-app">App</label>
          <select id="test-store-app" required value={appId} onChange={(event) => setAppId(event.target.value)}>
            <option value="">Select an app</option>
            {availableApps.map((app) => <option key={app.id} value={app.id}>{app.name}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="test-store-name">Store name</label>
          <input id="test-store-name" required minLength={2} maxLength={120} value={storeName} onChange={(event) => setStoreName(event.target.value)} />
        </div>
        <button className="btn btn-primary" type="submit" disabled={busy || availableApps.length === 0}>{busy ? 'Creating…' : 'Create test store'}</button>
      </form>
      <div className="stack">
        {(stores ?? []).map((store) => (
          <article className="card stack" key={store.id}>
            <div className="row-between">
              <div><strong>{store.name}</strong> <StatusBadge status={store.status} /><div className="small muted">App: {apps.find((app) => app.id === store.app_id)?.name ?? store.app_id}</div></div>
              <div className="row">
                <button className="btn btn-ghost btn-sm" onClick={() => void showLogs(store)}>Logs</button>
                <button className="btn btn-ghost btn-sm" onClick={() => void runStoreAction(store, 'reset')}>Reset</button>
                {store.status === 'active'
                  ? <button className="btn btn-ghost btn-sm" onClick={() => void runStoreAction(store, 'suspend')}>Suspend</button>
                  : <button className="btn btn-ghost btn-sm" onClick={() => void runStoreAction(store, 'resume')}>Resume</button>}
                <button className="btn btn-ghost btn-sm" onClick={() => void runStoreAction(store, 'delete')}>Delete</button>
              </div>
            </div>
            {logs[store.id] ? <pre className="small">{JSON.stringify(logs[store.id], null, 2)}</pre> : null}
          </article>
        ))}
        {!stores?.length ? <div className="empty"><strong>No test stores yet</strong>Create an app draft, then create its isolated test store.</div> : null}
      </div>
    </section>
  )
}
