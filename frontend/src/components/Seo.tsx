import { useEffect } from 'react'

const siteUrl = (import.meta.env.VITE_SITE_URL || 'https://mworigin.com').replace(/\/+$/, '')

export default function Seo({
  title,
  description,
  path,
  noindex = false,
}: {
  title: string
  description: string
  path: string
  noindex?: boolean
}) {
  useEffect(() => {
    const canonicalUrl = `${siteUrl}${path.startsWith('/') ? path : `/${path}`}`
    document.title = `${title} | Mworigin`

    function setMeta(selector: string, attributes: Record<string, string>, content: string) {
      let element = document.head.querySelector<HTMLMetaElement>(selector)
      if (!element) {
        element = document.createElement('meta')
        document.head.append(element)
      }
      Object.entries(attributes).forEach(([key, value]) => element?.setAttribute(key, value))
      element.setAttribute('content', content)
    }

    setMeta('meta[name="description"]', { name: 'description' }, description)
    setMeta('meta[name="robots"]', { name: 'robots' }, noindex ? 'noindex,nofollow' : 'index,follow')
    setMeta('meta[property="og:title"]', { property: 'og:title' }, `${title} | Mworigin`)
    setMeta('meta[property="og:description"]', { property: 'og:description' }, description)
    setMeta('meta[property="og:type"]', { property: 'og:type' }, 'website')
    setMeta('meta[property="og:url"]', { property: 'og:url' }, canonicalUrl)
    setMeta('meta[name="twitter:card"]', { name: 'twitter:card' }, 'summary')

    let canonical = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')
    if (!canonical) {
      canonical = document.createElement('link')
      canonical.rel = 'canonical'
      document.head.append(canonical)
    }
    canonical.href = canonicalUrl

    const structuredData = {
      '@context': 'https://schema.org',
      '@type': 'Organization',
      name: 'Mworigin',
      url: siteUrl,
      description: 'Discover local suppliers, compare catalogues and send structured business enquiries.',
    }
    let schema = document.head.querySelector<HTMLScriptElement>('#mw-organization-schema')
    if (!schema) {
      schema = document.createElement('script')
      schema.id = 'mw-organization-schema'
      schema.type = 'application/ld+json'
      document.head.append(schema)
    }
    schema.textContent = JSON.stringify(structuredData)
  }, [description, noindex, path, title])

  return null
}
