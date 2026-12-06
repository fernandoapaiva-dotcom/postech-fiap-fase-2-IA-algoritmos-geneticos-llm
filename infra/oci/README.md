# Implantação na OCI com autoscaling (pontuação extra do Tech Challenge)

> **Status (06/12/2026):** o Terraform foi validado pelo `Plan` e o `Apply` criou a rede, o Load Balancer e o pool, mas a criação das VMs (e, por consequência, a do autoscaling) ficou bloqueada por **"Out of host capacity"** (falta temporária de máquinas ARM gratuitas em São Paulo). O pool tenta de novo sozinho; quando houver capacidade, basta rodar o `Apply` outra vez. A escalabilidade automática foi demonstrada localmente com Kubernetes + HPA (ver [`../../k8s/README.md`](../../k8s/README.md)).

Esta pasta é a **infraestrutura como código (IaC)** da implantação em nuvem. O enunciado exige IaC para quem opta pela nuvem. Com um único `Apply`, ela cria:

```
Internet ──► Load Balancer (porta 80, Always Free 10 Mbps)
                 │  ROUND_ROBIN + health check em /saude
                 ▼
         Pool de VMs ARM (Ubuntu 24.04, 1 OCPU / 6 GB cada)
         └─ AUTOSCALING: 1 VM normalmente, até 2 quando a CPU passa de 60%
            cada VM: Docker ► mesma imagem da API do projeto (porta 8000)
```

## Arquivos

| Arquivo | O que faz |
|---|---|
| `provider.tf` | Configura o Terraform para a OCI |
| `variables.tf` | Tudo que é ajustável: tamanho, limites de CPU, chave da LLM, plano B |
| `rede.tf` | VCN, internet gateway, rota e firewall. Só o Load Balancer fica exposto; a API (8000) só aceita tráfego de dentro da rede |
| `load_balancer.tf` | Load Balancer gratuito, que faz o papel do nginx do `docker-compose` local |
| `computacao.tf` | "Receita" da VM, pool de VMs e a **regra de autoscaling por CPU** |
| `inicializacao.sh` | Roda no 1º boot de cada VM: instala o Docker, clona o repositório e sobe a API |
| `saidas.tf` | Mostra o endereço da API no fim do Apply |

## Antes de começar

- **Região:** os recursos Always Free só podem ser criados na sua **home region**, a que você escolheu ao criar a conta.
- **Cota ARM:** desde agosto de 2026, o Always Free dá **2 OCPUs e 12 GB** em Ampere A1. Por isso usamos 1 a 2 VMs de 1 OCPU e 6 GB. Não crie outras VMs ARM na conta, para não faltar cota.
- **Chave da LLM:** crie no Groq uma chave **só para a nuvem**. Se precisar revogar, a do seu PC continua funcionando.

## Passo a passo (pelo console, sem instalar nada)

1. **Compacte esta pasta `infra/oci`** num `.zip` (com os arquivos `.tf` na raiz do zip) ou use a opção **Folder** do Resource Manager.
2. Entre em **cloud.oracle.com** → menu ☰ → **Developer Services** → **Resource Manager** → **Stacks** → **Create stack**.
3. Em **My configuration**, escolha **.Zip file** e envie o `oci.zip` (ou **Folder** e selecione a pasta `oci`). Clique em **Next**.
4. Na tela de variáveis:
   - **llm_api_key:** cole a chave do Groq. É o único campo obrigatório.
   - Deixe o resto como está. `region` e `compartment_ocid` já vêm preenchidos.
   - Clique em **Next** e depois em **Create**.
5. Na página da stack, clique em **Plan**. Ele só mostra o que vai criar, sem criar nada, e deve terminar como **Succeeded**.
6. Clique em **Apply** e espere terminar (~5 min).
7. Na aba **Application information** (ou em **Outputs**), copie o `endereco_api`.
8. **Espere mais ~5 a 8 min.** A VM ainda está instalando o Docker e fazendo o build da API. Para acompanhar: **Networking** → **Load Balancers** → `tc-fase2-lb` → **Backend sets** → **Health** fica **OK**.
9. Abra o `endereco_api` (`http://IP/docs`) e teste o `/prever` e o `/explicar` com o `exemplo_exame.json`.

## Demonstrando o autoscaling (bom para o vídeo)

1. No console, abra **Compute** → **Instance pools** → `tc-fase2-pool`. Ele tem **1** instância.
2. No **Cloud Shell** (ícone `>_` no topo do console):
   ```bash
   git clone https://github.com/fernandoapaiva-dotcom/postech-fiap-fase-2-IA-algoritmos-geneticos-llm.git tc
   cd tc
   python3 scripts/teste_carga.py http://IP_DO_LOAD_BALANCER --minutos 15
   ```
3. Em alguns minutos, a CPU passa de 60% e o pool vai para **2** instâncias. A VM nova faz o build e entra no Load Balancer sozinha.
4. Quando a carga termina, a CPU cai e, depois do cool-down de 5 min, o pool volta para **1**.
5. **Prints sugeridos:**
   - o pool com 1 VM;
   - o pool com 2 VMs;
   - o backend set do Load Balancer com 2 backends OK;
   - o gráfico de CPU em **Instance pools** → **Metrics**.

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| `Out of host capacity` | Falta temporária de máquinas ARM gratuitas. Mude `indice_availability_domain` para 1 ou 2 (se a região tiver) ou tente mais tarde |
| Erro de limite/cota ao criar o pool ou o autoscaling | Verifique se não há outra VM ARM na conta. Como **plano B**, ponha `usar_autoscaling = false` (pool fixo com 1 VM) |
| Load Balancer com backend **Critical** por mais de 15 min | Informe uma `ssh_public_key`, entre na VM e veja `sudo tail -n 50 /var/log/cloud-init-output.log` |
| `/explicar` dá erro e o `/prever` funciona | A chave do Groq está errada ou foi revogada. Edite a variável na stack e faça novo Apply |

## Apagar tudo (para não ocupar a cota)

Na stack: **Destroy**. Isso remove VMs, pool, Load Balancer e rede. O estado do Terraform fica guardado no próprio Resource Manager, e nada disso vai para o Git.
