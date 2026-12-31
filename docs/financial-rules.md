# Regras financeiras

O modelo é genérico. Os exemplos são sintéticos. Valide o significado das colunas com a origem antes de importar.

- Cada venda exige pedido, venda e bruto. A coluna bruto é o total da linha, já multiplicado pela quantidade. Identifique itens com item ou SKU. Informe custos do pedido uma única vez ou repita os mesmos totais. Dados conflitantes são rejeitados.
- Para pagamentos use pedido, evento, liberacao e recebido. Inclua a venda no mesmo arquivo ou importe-a antes. Cada evento tem identificador estável. Uma reversão financeira usa valor negativo e ID próprio. O total recebido soma liberações até a data de cálculo.
- As deduções são comissao, tarifa, frete, desconto, imposto, reembolso e chargeback. Informe valores positivos. Cupom financiado pelo canal, bonus e ajuste entram como créditos. Ajuste pode ser negativo. Desconto é o custo do vendedor. Evite incluir o mesmo valor em dois campos.
- O esperado usa bruto menos deduções mais créditos. O campo liquido substitui a fórmula integralmente. Use-o apenas para um valor esperado já líquido. Cancelado=sim define esperado zero.
- Sem líquido, comissão, tarifa e frete precisam estar informados, inclusive zeros. Uma regra da categoria por canal e vigência pode fornecer comissão e tarifa. O percentual aplica-se ao bruto, arredondado ao centavo mais próximo com empate para cima. A regra mais recente anterior ou igual à venda prevalece. O recálculo atualiza regras e conserva versões anteriores.
- Diferença é recebido menos esperado. Dentro da tolerância, o pedido está conciliado, cancelado ou integralmente reembolsado. Abaixo do esperado, o vencimento define se o pedido aguarda repasse, está parcialmente recebido ou diverge. Sem previsão, fica com dados insuficientes. Excedentes acima da tolerância geram divergência.
- Exemplo de R$ 150,00 menos R$ 18,00, R$ 6,00 e R$ 12,00 resulta em R$ 114,00. Após vencimento, R$ 108,00 recebidos representam R$ 6,00 a menor.
- O painel filtra pedidos pela data de venda. O fluxo de caixa filtra liberações pela própria data. O fechamento registra ambos. Recalcule em Lojas e regras após mudança de dia ou de tarifa.
- A contribuição estimada deduz do esperado os custos de aquisição, fabricação, embalagem, operação e impostos cadastrados. Use os impostos de produto apenas para tributos adicionais. A margem divide contribuição pelo bruto. Markup divide preço pelo custo. A classificação por SKU contempla pedidos de item único. A estimativa omite despesas gerais e não representa lucro líquido.

O importador aceita CSV com vírgula, ponto e vírgula, tabulação ou barra vertical, UTF-8 ou Windows-1252, e primeira aba XLSX. Aceita datas ISO ou brasileiras e valores monetários com duas casas. Limites de 5 MB, 10.000 linhas e 80 colunas. A confirmação ignora linhas inválidas e registra motivos. Revise pedidos incompletos antes de confirmar.
