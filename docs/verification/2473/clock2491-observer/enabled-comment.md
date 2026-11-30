Root aktiverade den separat granskade instansen `lunden-2473-olw-20261130-0242907b2db74e50` kl.18:03:02,231152 UTC. Faktiska filter återlästes exakt före enable:

- signal_generate: `pid == 1080409 || pid == 1063655`
- signal_deliver: `common_pid == 1080409 || common_pid == 1063655`

1080409 är egen root-observer, 1063655 den nyss startade och exakt verifierade #2491-wrappern/startTicks1603578. Editor1064797 och shaderarbetare ingår inte. Ingen ptrace, global traceändring eller ytterligare native startades. Scriptet är oförändrat `e564fea9`; config SHA `207457249db6cda99dcc0520f9d99618c67f6783fe20c59fa022021d14404a11`.

Observerns gräns är500s och total yttre gräns600s med separat finalizer. Det självständiga #2491-provets native-timeout/deadline18:12:17 UTC ändras inte. Insamlingsutfallet återstår; ingen spontan143, signalavsändare eller fix påstås.
