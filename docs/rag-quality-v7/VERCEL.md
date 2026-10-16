# Make the intended WATAN deployment publicly accessible

These are instructions only; this patch does not change project protection.

1. Sign in to the Vercel dashboard and select `warisan_project` in the correct team.
2. Open **Settings → Deployment Protection** (the dashboard may expose Deployment Protection directly in the project sidebar).
3. In **Vercel Authentication**, turn protection **off** and **Save**. This affects the project's existing deployments protected by that feature, not only the currently open preview.
4. If you want previews protected, use the environment controls or a supported domain-specific Deployment Protection Exception instead of disabling authentication project-wide.
5. Test the intended public URL in a signed-out/private browser. It must load the app without a Vercel sign-in redirect. If it remains blocked, inspect separately configured Password Protection/Trusted IPs.

Keep the website-to-H200 gateway token and backend/model authentication enabled. Public frontend access does not require public unauthenticated vLLM/API access. Enabling public access is not proof that the backend is production-ready.

Verified against [Vercel Authentication documentation](https://vercel.com/docs/deployment-protection/methods-to-protect-deployments/vercel-authentication) and [Deployment Protection Exceptions](https://vercel.com/docs/deployment-protection/methods-to-bypass-deployment-protection/deployment-protection-exceptions), checked 16 October 2026.
