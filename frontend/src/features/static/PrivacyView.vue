<template>
  <div id="privacy-top" class="ulg-legal ulg-privacy">
    <section class="ulg-hero" aria-labelledby="privacy-heading">
      <div class="ulg-hero-copy">
        <p class="ulg-eyebrow"><span class="ulg-status-dot" aria-hidden="true" /> GRADORBIT / PRIVACY</p>
        <h1 id="privacy-heading">Your privacy, <span>made clear.</span></h1>
        <p class="ulg-lead">Plain-language summary of what this application stores and why.</p>
        <div class="ulg-hero-links">
          <a class="ulg-button ulg-button-primary" href="#privacy-stored">Explore the policy <span aria-hidden="true">↗</span></a>
          <RouterLink class="ulg-button ulg-button-outline" to="/profile">View your profile <span aria-hidden="true">→</span></RouterLink>
        </div>
      </div>
      <div class="ulg-hero-art" aria-hidden="true">
        <div class="ulg-orbit ulg-orbit-outer" />
        <div class="ulg-orbit ulg-orbit-inner" />
        <div class="ulg-art-shadow" />
        <div class="ulg-float ulg-float-main">
          <span class="ulg-shield">
            <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M16 3.5 26 8v7.1c0 5.8-4.4 10.5-10 13.4C10.4 25.6 6 20.9 6 15.1V8l10-4.5Z" /><path d="m11.5 15.8 3 3 6-6" />
            </svg>
          </span>
          <strong>Privacy first</strong><small>Understand how your data is used</small>
        </div>
        <div class="ulg-float ulg-float-one"><span>◈</span> Your information</div>
        <div class="ulg-float ulg-float-two"><span>✓</span> Your controls</div>
      </div>
    </section>

    <nav class="ulg-quick-notes" aria-label="Privacy overview">
      <a class="ulg-quick-note" href="#privacy-stored"><span class="ulg-quick-icon" aria-hidden="true">01</span><span><strong>What you share</strong><small>Account, profile and activity</small></span></a>
      <a class="ulg-quick-note" href="#privacy-never"><span class="ulg-quick-icon" aria-hidden="true">02</span><span><strong>What we don't do</strong><small>No advertiser data sales</small></span></a>
      <a class="ulg-quick-note" href="#privacy-controls"><span class="ulg-quick-icon" aria-hidden="true">03</span><span><strong>Your controls</strong><small>Review your profile details</small></span></a>
    </nav>

      <div class="ulg-content">
        <div class="ulg-intro">
          <span class="ulg-mini-eyebrow">THE ESSENTIALS</span>
          <h2>A clearer view of your information</h2>
          <p>Jump between sections or read from top to bottom.</p>
        </div>

        <section id="privacy-stored" class="ulg-card" aria-labelledby="privacy-stored-heading">
          <div class="ulg-card-title-row"><span class="ulg-section-icon" aria-hidden="true">01</span><div><p class="ulg-section-kicker">INFORMATION</p><h2 id="privacy-stored-heading">What we store</h2></div></div>
          <ul class="ulg-feature-list">
            <li><strong>Account:</strong> your email address and a salted password hash. Passwords are never stored or logged in plain text.</li>
            <li><strong>Profile:</strong> the answers you provide in onboarding (academics, English test, budget, destinations, intake). These drive eligibility, cost and matching computations only.</li>
            <li><strong>Your activity:</strong> saved programs, comparison sets, recommendation runs, cost/loan/ROI scenarios you create. Each run keeps a snapshot of the inputs used, so past results stay reproducible.</li>
            <li><strong>Administration:</strong> reviewers' fact decisions and system audit events (who changed what, when, with which request id). Audit entries are append-only.</li>
          </ul>
        </section>

        <section id="privacy-never" class="ulg-card" aria-labelledby="privacy-never-heading">
          <div class="ulg-card-title-row"><span class="ulg-section-icon" aria-hidden="true">02</span><div><p class="ulg-section-kicker">OUR BOUNDARIES</p><h2 id="privacy-never-heading">What we never do</h2></div></div>
          <ul class="ulg-feature-list ulg-check-list">
            <li>No selling or sharing your personal data with advertisers.</li>
            <li>No putting tokens or private data in URLs; sessions use HttpOnly cookies only.</li>
            <li>No hidden tracking - the app loads no third-party analytics in this release.</li>
            <li>No automated scraping of sources whose usage policy does not permit it; refresh jobs record retrieval metadata and never publish unreviewed values.</li>
          </ul>
        </section>

        <section id="privacy-controls" class="ulg-card" aria-labelledby="privacy-controls-heading">
          <div class="ulg-card-title-row"><span class="ulg-section-icon" aria-hidden="true">03</span><div><p class="ulg-section-kicker">YOUR CHOICES</p><h2 id="privacy-controls-heading">Your controls</h2></div></div>
          <p>
            You can view your stored profile at any time under <RouterLink to="/profile">Profile</RouterLink>.
            Account deletion and data export are not enabled in this release; when they are, they will
            require identity verification and follow the documented retention policy.
          </p>
          <div class="ulg-inline-action"><RouterLink to="/profile">Review your stored profile <span aria-hidden="true">↗</span></RouterLink></div>
        </section>

        <div class="ulg-bottom-bar"><span>GradOrbit · Privacy</span><a href="#privacy-top">Back to top ↑</a></div>
      </div>
  </div>
</template>

<style src="./legal-pages.css"></style>
