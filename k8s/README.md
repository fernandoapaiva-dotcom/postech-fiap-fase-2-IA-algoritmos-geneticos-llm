# Escalabilidade automática com Kubernetes (HPA), local e gratuito

Esta pasta demonstra o **requisito 2 do Tech Challenge**: *"configurar recursos de escalabilidade automática para lidar com variações de demanda"*.

O `docker-compose.yml` roda **3 réplicas fixas**. Aqui, o **Kubernetes** do Docker Desktop **cria e remove réplicas sozinho** conforme a CPU, com o **HPA (Horizontal Pod Autoscaler)**.

```
Teste de carga ──► Service tc-api (localhost:8081, balanceia)
                        │
                        ▼
              Deployment tc-api: 1 réplica ──(CPU > 50%)──► até 4 réplicas
                        ▲                                       │
                        └──────── HPA mede a CPU a cada ~15 s ◄─┘
```

| Arquivo | O que faz |
|---|---|
| `deployment.yaml` | As réplicas da API (mesma imagem do Dockerfile), com reserva de CPU e health checks em `/saude` |
| `service.yaml` | Balanceador interno do Kubernetes, que substitui o nginx. Acesso em `http://localhost:8081` |
| `hpa.yaml` | **A regra de autoscaling:** de 1 a 4 réplicas, alvo de 50% de CPU |
| `metrics-server-patch.json` | Ajuste para o medidor de CPU funcionar no Docker Desktop |
| `../scripts/teste_carga.py` | Gera carga para mostrar o autoscaling acontecendo |

## Passo a passo (PowerShell, dentro da pasta do repositório)

### 1. Ligar o Kubernetes no Docker Desktop (uma vez só)

No Docker Desktop: **Settings** (engrenagem) → **Kubernetes** → marque **Enable Kubernetes** → **Apply & restart**. Se ele perguntar o tipo de cluster, escolha **kubeadm**. Espere o ícone do Kubernetes ficar verde (alguns minutos).

Confira:

```powershell
kubectl get nodes
```

Deve aparecer `docker-desktop   Ready`.

### 2. Instalar o medidor de CPU (metrics-server, uma vez só)

O HPA precisa saber o uso de CPU, e o Docker Desktop não traz esse medidor:

```powershell
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl patch deployment metrics-server -n kube-system --type=json --patch-file k8s\metrics-server-patch.json
```

Espere uns 60 s e teste com `kubectl top nodes`. Se mostrar CPU e memória, está funcionando.

### 3. Construir a imagem e criar o Secret da LLM

```powershell
docker build -t tc-api:local .
kubectl create secret generic tc-llm --from-env-file=.env
```

O Secret leva as variáveis do seu `.env` (chave do Groq) para dentro do Kubernetes. O `.env` continua fora do Git.

### 4. Subir a API com autoscaling

```powershell
kubectl apply -f k8s\deployment.yaml -f k8s\service.yaml -f k8s\hpa.yaml
kubectl get pods,svc,hpa
```

Espere o pod ficar `Running` e `1/1`. Abra **http://localhost:8081/docs** e teste o `/prever` e o `/explicar` com o `exemplo_exame.json`.

### 5. Demonstrar o autoscaling (o momento do vídeo 🎬)

Abra **dois terminais** no VS Code (botão **+** do painel do terminal):

**Terminal 1:** acompanhe o HPA e as réplicas, que atualizam sozinhos:

```powershell
kubectl get hpa tc-api --watch
```

**Terminal 2:** gere carga por 5 minutos:

```powershell
python scripts\teste_carga.py http://localhost:8081 --minutos 5
```

O que você vai ver no terminal 1:
1. **Antes:** `cpu: 1%/50%`, `REPLICAS 1`.
2. **Durante a carga:** a CPU passa de 50% e as `REPLICAS` vão subindo (2, 3, até 4) **sozinhas**.
3. **Depois da carga:** a CPU cai e, após ~2 min, as réplicas voltam para 1.

Para ver as réplicas sendo criadas, rode `kubectl get pods --watch` num terceiro terminal.

**Prints sugeridos para o relatório:**
- o `kubectl get hpa` antes e no pico;
- o `kubectl get pods` com as 4 réplicas;
- o `kubectl top pods`.

### 6. Desligar

```powershell
kubectl delete -f k8s\hpa.yaml -f k8s\service.yaml -f k8s\deployment.yaml
kubectl delete secret tc-llm
```

Para liberar memória do PC, você também pode desmarcar **Enable Kubernetes** no Docker Desktop.

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| Pod em `ErrImageNeverPull` | A imagem não foi achada. Rode de novo o `docker build -t tc-api:local .`. Se o seu Docker Desktop usa cluster **kind**, rode também `kind load docker-image tc-api:local` ou troque o tipo para **kubeadm** |
| HPA mostra `<unknown>/50%` | O metrics-server ainda não está pronto ou faltou o *patch* do passo 2. Espere 1 a 2 min e confira `kubectl top pods` |
| Pod em `CrashLoopBackOff` | Veja o erro com `kubectl logs deploy/tc-api` |
| `localhost:8081` não abre | Confira em `kubectl get svc tc-api` se o `EXTERNAL-IP` está como `localhost` |
| As réplicas não sobem | Aumente a carga: `--conexoes 60` |

## Como isso responde ao enunciado

- **Escalabilidade automática:** o HPA ajusta as réplicas conforme a demanda, sem intervenção.
- **Infraestrutura como código:** tudo está declarado nesses YAML, versionados no repositório.
- **Mesma imagem em todo lugar:** o Dockerfile serve para o compose, o Kubernetes e a nuvem.
- **Na nuvem** (pontuação extra), a mesma lógica vira o autoscaling da OCI (`infra/oci/`) ou um Kubernetes gerenciado.
