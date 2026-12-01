<template>
  <div id="terms-top" class="ulg-legal ulg-terms">
    <section class="ulg-hero" aria-labelledby="terms-heading">
      <div class="ulg-hero-copy">
        <p class="ulg-eyebrow"><span class="ulg-status-dot" aria-hidden="true" /> GRADORBIT / TERMS &amp; LIMITATIONS</p>
        <h1 id="terms-heading">Know the details. <span>Decide with confidence.</span></h1>
        <p class="ulg-lead">Read this before relying on anything this tool tells you.</p>
        <div class="ulg-hero-links">
          <a class="ulg-button ulg-button-primary" href="#terms-decisions">Read the limitations <span aria-hidden="true">↗</span></a>
          <RouterLink class="ulg-button ulg-button-outline" to="/discover">Explore programs <span aria-hidden="true">→</span></RouterLink>
        </div>
      </div>
      <div class="ulg-hero-art" aria-hidden="true">
        <div class="ulg-orbit ulg-orbit-outer" />
        <div class="ulg-orbit ulg-orbit-inner" />
        <div class="ulg-art-shadow" />
        <div class="ulg-float ulg-float-main">
          <span class="ulg-shield">
            <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M9 4h11l6 6v15a3 3 0 0 1-3 3H9a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3Zm11 0v6h6M11 12h4m-4 5h10m-10 5h10" />
            </svg>
          </span>
          <strong>Evidence first</strong><small>Clear facts, visible limitations</small>
        </div>
        <div class="ulg-float ulg-float-one"><span>✦</span> Know the evidence</div>
        <div class="ulg-float ulg-float-two"><span>✓</span> Check the source</div>
      </div>
    </section>

    <nav class="ulg-quick-notes" aria-label="Terms overview">
      <a class="ulg-quick-note" href="#terms-decisions"><span class="ulg-quick-icon" aria-hidden="true">01</span><span><strong>No admission guarantees</strong><small>Support for decisions, not promises</small></span></a>
      <a class="ulg-quick-note" href="#terms-data"><span class="ulg-quick-icon" aria-hidden="true">02</span><span><strong>Visible data quality</strong><small>Evidence is labelled clearly</small></span></a>
      <a class="ulg-quick-note" href="#terms-tools"><span class="ulg-quick-icon" aria-hidden="true">03</span><span><strong>Illustrative estimates</strong><small>Costs and ROI are not predictions</small></span></a>
      <a class="ulg-quick-note" href="#terms-sources"><span class="ulg-quick-icon" aria-hidden="true">04</span><span><strong>Sources and review</strong><small>How information is checked</small></span></a>
    </nav>

      <div class="ulg-content">
        <div class="ulg-intro">
          <span class="ulg-mini-eyebrow">HOW TO USE GRADORBIT</span>
          <h2>Helpful tools. Clear expectations.</h2>
          <p>Understand how recommendations, estimated costs, and evidence should be interpreted.</p>
        </div>

        <section id="terms-decisions" class="ulg-card" aria-labelledby="terms-decisions-heading">
          <div class="ulg-card-title-row"><span class="ulg-section-icon" aria-hidden="true">01</span><div><p class="ulg-section-kicker">DECISION SUPPORT</p><h2 id="terms-decisions-heading">Decision support, not decisions</h2></div></div>
          <p>
            This is an evidence-first decision-support tool. It does <strong>not</strong> guarantee or
            imply admission, scholarship awards, visa approval, employment, salary levels or return on
            investment. Tiers ("Ambitious", "Target", "Safer-fit") describe how your profile compares to
            published requirements and preferences - they are not admission probabilities.
          </p>
          <div class="ulg-note"><span aria-hidden="true">!</span> Fit tiers compare available evidence; they are not admission probabilities.</div>
        </section>

        <section id="terms-data" class="ulg-card" aria-labelledby="terms-data-heading">
          <div class="ulg-card-title-row"><span class="ulg-section-icon" aria-hidden="true">02</span><div><p class="ulg-section-kicker">DATA TRANSPARENCY</p><h2 id="terms-data-heading">Data quality is visible, not implied</h2></div></div>
          <ul class="ulg-feature-list">
            <li>Facts carry a status: <em>verified</em>, <em>unverified</em>, <em>estimated</em>, <em>stale</em>, <em>conflicted</em> or <em>unavailable</em>.</li>
            <li>Unknown values are shown as "Not available" and excluded from totals - never displayed as zero.</li>
            <li>Money facts keep their currency, time period, academic year/intake and source. Conversions show the rate, its date and its source.</li>
            <li>Some catalogue entries in this deployment are clearly labelled synthetic demo fixtures (example.invalid domains). They are for demonstration only.</li>
          </ul>
        </section>

        <section id="terms-tools" class="ulg-card" aria-labelledby="terms-tools-heading">
          <div class="ulg-card-title-row"><span class="ulg-section-icon" aria-hidden="true">03</span><div><p class="ulg-section-kicker">ESTIMATES AND SCENARIOS</p><h2 id="terms-tools-heading">Tools are illustrative</h2></div></div>
          <p>
            Cost estimates combine published facts with stated assumptions; loan scenarios are
            illustrative amortization schedules and not financial advice - approval and terms are never
            guaranteed. ROI views report evidence scope (program, institution, subject, country or broad
            benchmark) and say "no positive surplus" or "unknown" rather than inventing a payback period.
          </p>
        </section>

        <section id="terms-sources" class="ulg-card" aria-labelledby="terms-sources-heading">
          <div class="ulg-card-title-row"><span class="ulg-section-icon" aria-hidden="true">04</span><div><p class="ulg-section-kicker">VERIFICATION</p><h2 id="terms-sources-heading">Sources and automated refresh</h2></div></div>
          <p>
            Only sources whose recorded usage policy permits automated fetching are refreshed, retrieval
            metadata is stored, and no fetched value is published without passing validation and the
            human review queue. Every review action and administrative change is recorded in an
            append-only audit log.
          </p>
        </section>

        <div class="ulg-bottom-bar"><span>GradOrbit · Terms and limitations</span><a href="#terms-top">Back to top ↑</a></div>
      </div>
  </div>
</template>

<style src="./legal-pages.css"></style>
