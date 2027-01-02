package com.cindersofchaos.admin;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.text.Editable;
import android.text.InputType;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.TextWatcher;
import android.text.style.ForegroundColorSpan;
import android.view.View;
import android.view.ViewGroup;
import android.widget.CheckBox;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.core.view.ViewCompat;

import com.google.android.material.button.MaterialButton;
import com.google.android.material.button.MaterialButtonToggleGroup;
import com.google.android.material.card.MaterialCardView;
import com.google.android.material.checkbox.MaterialCheckBox;
import com.google.android.material.chip.Chip;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.google.android.material.textfield.TextInputLayout;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Comandos: the quick admin actions (message to everyone, kick, login, server version) and every action of the in-game
 * admin panel, as a searchable list grouped by category with a form per action. The panel actions go through
 * chaos-ctl.sh catalog / panel and run as the admin character set in Config, with that character's group.
 */
final class CommandsTab {
    final View root;
    private final MainActivity a;
    private final Ui ui;
    private final LinearLayout quick;
    private final LinearLayout catalogPage;
    private final MainActivity.ResultCard result;
    private final TextView catInfo;
    private final TextInputLayout search;
    private final LinearLayout list;
    private JSONArray catalog = new JSONArray(); // flat list of {cat, id, name, description, params, confirm, dangerous}
    private final Set<String> open = new HashSet<>();
    private SpectateCard spectate; // Ações rápidas > Assistir jogador (set in buildQuick)

    // O798: Ações rápidas as folded cards in sections, a chip row that picks a section and a search over every card
    private static final class Entry {
        final Ui.Fold fold;
        final String section;

        Entry(Ui.Fold fold, String section) {
            this.fold = fold;
            this.section = section;
        }
    }

    private final List<Entry> entries = new ArrayList<>();
    private final Map<String, TextView> sectionHeads = new LinkedHashMap<>();
    private final Map<String, Chip> chips = new LinkedHashMap<>();
    private TextInputLayout quickSearch;
    private TextView quickEmpty;
    private String chosen = FoldInfo.ALL;

    CommandsTab(MainActivity a) {
        this.a = a;
        this.ui = a.ui;
        LinearLayout page = ui.page();
        // O798: the page takes the first focus, so the search field does not open the keyboard when the tab shows
        page.setFocusableInTouchMode(true);

        MaterialButtonToggleGroup seg = new MaterialButtonToggleGroup(a);
        seg.setSingleSelection(true);
        seg.setSelectionRequired(true);
        MaterialButton bQuick = ui.secondary("Ações rápidas", 0);
        bQuick.setId(View.generateViewId());
        bQuick.setCheckable(true);
        MaterialButton bPanel = ui.secondary("Painel do jogo", 0);
        bPanel.setId(View.generateViewId());
        bPanel.setCheckable(true);
        seg.addView(bQuick, Ui.weight(1f));
        seg.addView(bPanel, Ui.weight(1f));
        page.addView(seg, Ui.matchWrap());

        result = a.new ResultCard();
        page.addView(result.card, ui.gap(12));

        quick = ui.column();
        buildQuick();
        page.addView(quick, Ui.matchWrap());

        catalogPage = ui.column();
        MaterialCardView head = ui.titledCard("Painel de admin do jogo");
        LinearLayout hb = Ui.body(head);
        hb.addView(ui.hint("Tudo o que o painel de admin faz dentro do jogo: banir, itens, premium, spawn, eventos. Roda "
                + "como o personagem admin da aba Config (pode estar offline), com o grupo dele."));
        catInfo = ui.text("");
        catInfo.setPadding(0, ui.dp(8), 0, 0);
        hb.addView(catInfo);
        search = ui.field("Buscar (ex.: ban, item, spawn)", null, "", 0);
        search.setStartIconDrawable(R.drawable.ic_search);
        search.setStartIconTintList(android.content.res.ColorStateList.valueOf(ui.muted));
        hb.addView(search, ui.gap(12));
        MaterialButton reload = ui.secondary("Atualizar lista", R.drawable.ic_refresh);
        reload.setOnClickListener(v -> fetchCatalog());
        hb.addView(reload, ui.gap(8));
        catalogPage.addView(head, Ui.matchWrap());
        list = ui.column();
        catalogPage.addView(list, ui.gap(12));
        page.addView(catalogPage, Ui.matchWrap());

        if (search.getEditText() != null) {
            search.getEditText().addTextChangedListener(new TextWatcher() {
                @Override
                public void beforeTextChanged(CharSequence s, int st, int c, int af) {
                }

                @Override
                public void onTextChanged(CharSequence s, int st, int b, int c) {
                    fillList();
                }

                @Override
                public void afterTextChanged(Editable e) {
                }
            });
        }

        seg.addOnButtonCheckedListener((g, id, checked) -> {
            if (checked) {
                quick.setVisibility(id == bQuick.getId() ? View.VISIBLE : View.GONE);
                catalogPage.setVisibility(id == bPanel.getId() ? View.VISIBLE : View.GONE);
                if (id == bPanel.getId()) {
                    stopSpectate();
                }
            }
        });
        seg.check(bQuick.getId());
        quick.setVisibility(View.VISIBLE);
        catalogPage.setVisibility(View.GONE);

        loadCachedCatalog();
        ScrollView sv = new ScrollView(a);
        sv.addView(page, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));
        root = sv;
    }

    // ------------------------------------------------------------------------------------------------ quick actions

    /** Stops the live view (the tab, the segment or the app was left). */
    void stopSpectate() {
        if (spectate != null) {
            spectate.stop("Parado ao sair da tela.");
        }
    }

    private void buildQuick() {
        buildQuickBar();
        // message to everyone
        MaterialCardView msgCard = ui.titledCard("Aviso para todos");
        LinearLayout mb = Ui.body(msgCard);
        TextInputLayout msg = ui.field("Mensagem", "Aparece para todos os jogadores online (até 200 letras).", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        mb.addView(msg);
        MaterialButton send = ui.primary("Enviar aviso", R.drawable.ic_send);
        send.setOnClickListener(v -> {
            String t = Ui.value(msg);
            if (t.isEmpty()) {
                msg.setError("Escreva a mensagem.");
                return;
            }
            msg.setError(null);
            ctl("Aviso", "broadcast " + Ssh.sq(t), 20, () -> Ui.setValue(msg, ""));
        });
        mb.addView(send, ui.gap(8));
        add(msgCard, R.drawable.ic_send);

        // kick
        MaterialCardView kickCard = ui.titledCard("Expulsar um personagem");
        LinearLayout kb = Ui.body(kickCard);
        TextInputLayout kickName = ui.field("Nome do personagem", "Ele é desconectado; pode entrar de novo.", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS);
        kb.addView(kickName);
        MaterialButton kick = ui.danger("Expulsar", 0);
        kick.setOnClickListener(v -> {
            String n = Ui.value(kickName);
            if (n.isEmpty()) {
                kickName.setError("Escreva o nome.");
                return;
            }
            kickName.setError(null);
            a.confirm("Expulsar " + n + "?", "O personagem é desconectado do jogo.", "Expulsar", true,
                    () -> ctl("Expulsar " + n, "kick " + Ssh.sq(n), 20, null));
        });
        kb.addView(kick, ui.gap(8));
        add(kickCard, R.drawable.ic_stop);

        // live view of a character (server/README.md "Live spectator")
        spectate = new SpectateCard(a);
        add(spectate.card, R.drawable.ic_search);

        // login
        MaterialCardView loginCard = ui.titledCard("Login");
        LinearLayout lb = Ui.body(loginCard);
        lb.addView(ui.hint("Fechar impede novos logins; quem está online continua jogando."));
        MaterialButton close = ui.danger("Fechar login", 0);
        close.setOnClickListener(v -> a.confirm("Fechar o login?", "Ninguém mais entra até você abrir de novo.",
                "Fechar", true, () -> ctl("Fechar login", "close", 20, null)));
        MaterialButton openB = ui.secondary("Abrir login", 0);
        openB.setOnClickListener(v -> ctl("Abrir login", "open", 20, null));
        lb.addView(ui.evenRow(openB, close), ui.gap(8));
        add(loginCard, R.drawable.ic_key);

        // version
        MaterialCardView upCard = ui.titledCard("Versão do servidor");
        LinearLayout ub = Ui.body(upCard);
        TextInputLayout tag = ui.field("Versão (tag)", "Uma versão pronta do GitHub, ex.: winpkg-41.", "", 0);
        ub.addView(tag);
        MaterialButton now = ui.danger("Atualizar agora", 0);
        now.setOnClickListener(v -> update(tag, "now"));
        MaterialButton atSave = ui.secondary("No save diário", 0);
        atSave.setOnClickListener(v -> update(tag, "at-save"));
        ub.addView(ui.evenRow(atSave, now), ui.gap(8));
        MaterialButton progress = ui.secondary("Ver andamento", R.drawable.ic_nav_logs);
        progress.setOnClickListener(v -> {
            a.showTab(MainActivity.TAB_LOGS, true);
            a.logs.openUpdate();
        });
        MaterialButton rollback = ui.danger("Voltar versão", 0);
        rollback.setOnClickListener(v -> a.confirm("Voltar para a versão anterior?",
                "O servidor para, volta para a versão anterior e liga de novo.", "Voltar agora", true,
                () -> ctl("Voltar versão", "rollback now", 30, null)));
        ub.addView(ui.evenRow(progress, rollback), ui.gap(4));
        ub.addView(ui.help("Por tag: o layout padrão (/opt/chaos). No kit Linux (/opt/chaos-trial) use Atualizar "
                + "servidor no Painel."), ui.gap(8));
        add(upCard, R.drawable.ic_backup).more(rollback);

        buildXp();
        buildClientPair();
        buildPairKey();
        buildBeta();
        buildClientServicesImpl();
        buildCfTunnel();
        buildSiteCloudflare();
        buildAccounts();
        buildMiniEvents();
        buildDiscord();
        buildDiscordBot();
        buildHelpAi();
        buildPayments();
        buildOAuth();
        buildHealth();
        buildFailsafe();
        buildWideSpellIds();
        buildLaunchCheck();
        buildServerUser();
        buildVps();
        buildServices();
        buildTesters();
        buildJourney();
        buildBotMap();
        buildBotCheck();
        buildSiteClient();
        buildR2();
        buildMapInbox();
        buildHouseFix();
        buildHouseStore();
        buildWorld();
        buildRevealMap();
        buildSiteMap();
        buildSpawnData();
        buildRealmSwap();
        buildReloadFile();
        layoutQuick();
    }

    // ------------------------------------------------------------------------------------------------ O798 layout

    /** The search field and the chip row over the quick cards. */
    private void buildQuickBar() {
        quickSearch = ui.field("Buscar ação (ex.: testers, backup)", null, "", 0);
        quickSearch.setStartIconDrawable(R.drawable.ic_search);
        quickSearch.setStartIconTintList(android.content.res.ColorStateList.valueOf(ui.muted));
        quickSearch.setEndIconMode(TextInputLayout.END_ICON_CLEAR_TEXT);
        quickSearch.setEndIconContentDescription("Limpar a busca");
        quick.addView(quickSearch, ui.gap(12));
        if (quickSearch.getEditText() != null) {
            quickSearch.getEditText().addTextChangedListener(new TextWatcher() {
                @Override
                public void beforeTextChanged(CharSequence s, int st, int c, int af) {
                }

                @Override
                public void onTextChanged(CharSequence s, int st, int b, int c) {
                    filterQuick();
                }

                @Override
                public void afterTextChanged(Editable e) {
                }
            });
        }
        LinearLayout row = ui.row();
        List<String> ids = new ArrayList<>();
        ids.add(FoldInfo.ALL);
        ids.addAll(FoldInfo.sectionIds());
        android.content.res.ColorStateList back = new android.content.res.ColorStateList(
                new int[][]{{android.R.attr.state_checked}, {}}, new int[]{ui.raised, ui.surface});
        android.content.res.ColorStateList words = new android.content.res.ColorStateList(
                new int[][]{{android.R.attr.state_checked}, {}}, new int[]{ui.text, ui.text2});
        android.content.res.ColorStateList rim = new android.content.res.ColorStateList(
                new int[][]{{android.R.attr.state_checked}, {}}, new int[]{ui.edgeStrong, ui.edge});
        for (String id : ids) {
            Chip chip = new Chip(a);
            chip.setText(FoldInfo.sectionTitle(id));
            chip.setCheckable(true);
            chip.setCheckedIconVisible(false);
            chip.setChipBackgroundColor(back);
            chip.setTextColor(words);
            chip.setChipStrokeColor(rim);
            chip.setChipStrokeWidth(ui.dp(1));
            chip.setOnClickListener(v -> choose(id));
            LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT);
            if (!chips.isEmpty()) {
                p.leftMargin = ui.dp(8);
            }
            row.addView(chip, p);
            chips.put(id, chip);
        }
        android.widget.HorizontalScrollView hs = new android.widget.HorizontalScrollView(a);
        hs.setHorizontalScrollBarEnabled(false);
        hs.addView(row);
        quick.addView(hs, ui.gap(4));
        String saved = a.store.get("fold.comandos.section", FoldInfo.ALL);
        chosen = FoldInfo.sectionTitle(saved).isEmpty() ? FoldInfo.ALL : saved;
    }

    /** A quick card, folded, in its section (FoldInfo.SECTION_OF by its title). */
    private Ui.Fold add(MaterialCardView card, int icon) {
        Ui.Fold f = ui.fold(card, "comandos", icon, false);
        entries.add(new Entry(f, FoldInfo.section(f.title)));
        return f;
    }

    /** The cards under one heading per section, in the order of FoldInfo.SECTIONS. */
    private void layoutQuick() {
        for (String id : FoldInfo.sectionIds()) {
            int n = 0;
            for (Entry e : entries) {
                if (e.section.equals(id)) {
                    n++;
                }
            }
            if (n == 0) {
                continue;
            }
            TextView head = ui.text(FoldInfo.sectionTitle(id) + "  ·  " + n);
            head.setTextColor(ui.text2);
            head.setTextSize(13);
            head.setTypeface(Ui.MEDIUM);
            head.setPadding(ui.dp(4), 0, 0, 0);
            ViewCompat.setAccessibilityHeading(head, true);
            quick.addView(head, ui.gap(20));
            sectionHeads.put(id, head);
            boolean first = true;
            for (Entry e : entries) {
                if (e.section.equals(id)) {
                    quick.addView(e.fold.card, ui.gap(first ? 8 : 6));
                    first = false;
                }
            }
        }
        quickEmpty = ui.hint("Nenhuma ação com esse nome. Tente outra palavra.");
        quickEmpty.setPadding(ui.dp(4), 0, 0, 0);
        quickEmpty.setVisibility(View.GONE);
        quick.addView(quickEmpty, ui.gap(16));
        choose(chosen);
    }

    private void choose(String id) {
        chosen = id;
        a.store.put("fold.comandos.section", id);
        for (Map.Entry<String, Chip> c : chips.entrySet()) {
            c.getValue().setChecked(c.getKey().equals(id));
        }
        filterQuick();
    }

    /** Shows the cards of the chosen chip, or with text in the field the cards of any section that match it. */
    private void filterQuick() {
        if (quickEmpty == null) {
            return; // still building
        }
        String q = Ui.value(quickSearch);
        Set<String> shown = new HashSet<>();
        for (Entry e : entries) {
            boolean vis = FoldInfo.visible(e.section, chosen, q, e.fold.searchText());
            e.fold.card.setVisibility(vis ? View.VISIBLE : View.GONE);
            if (vis) {
                shown.add(e.section);
            }
        }
        for (Map.Entry<String, TextView> h : sectionHeads.entrySet()) {
            h.getValue().setVisibility(shown.contains(h.getKey()) ? View.VISIBLE : View.GONE);
        }
        quickEmpty.setVisibility(shown.isEmpty() ? View.VISIBLE : View.GONE);
    }

    // XP rate: config.lua experienceStages = the release's stages x N (chaos-ctl.sh xp-rate)
    private void buildXp() {
        MaterialCardView c = ui.titledCard("Taxa de XP");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text("Toque em Ver para ler o config.lua");
        b.addView(now);
        TextInputLayout mult = ui.field("Multiplicador", "1 a 100. x10 = os estágios de XP da release vezes 10. "
                + "Atualizar servidor mantém o valor.", "", InputType.TYPE_CLASS_NUMBER);
        b.addView(mult, ui.gap(8));
        MaterialButton see = ui.secondary("Ver", R.drawable.ic_refresh);
        see.setOnClickListener(v -> a.ctlAction("xp-rate show", 30, f -> {
            if (!f.ok) {
                result.show("Taxa de XP", f);
                return;
            }
            String xp = "", exp = "";
            for (String line : f.raw.split("\n")) {
                if (line.startsWith("xp=")) {
                    xp = line.substring(3);
                } else if (line.startsWith("rateExp=")) {
                    exp = line.substring(8);
                }
            }
            now.setText("Agora: " + (xp.equals("custom") ? "tabela editada à mão" : xp.equals("x1") ? "x1 (padrão)" : xp)
                    + (exp.isEmpty() ? "" : "  ·  rateExp " + exp));
        }));
        MaterialButton later = ui.secondary("Gravar (próximo reinício)", 0);
        later.setOnClickListener(v -> xpSet(mult, false));
        MaterialButton nowB = ui.danger("Gravar e reiniciar", 0);
        nowB.setOnClickListener(v -> xpSet(mult, true));
        MaterialButton reset = ui.flat("Voltar ao padrão (x1)", 0);
        reset.setOnClickListener(v -> a.confirm("Voltar a XP ao padrão?", "Os estágios da release, sem multiplicador. "
                + "Vale no próximo reinício.", "Voltar", false, () -> ctl("Taxa de XP padrão", "xp-rate reset", 30, null)));
        b.addView(ui.evenRow(see, reset), ui.gap(8));
        b.addView(ui.evenRow(later, nowB), ui.gap(4));
        add(c, 0).mirror(now).more(reset);
    }

    private void xpSet(TextInputLayout mult, boolean restart) {
        int n = UpdateInfo.num(Ui.value(mult));
        if (n < 1 || n > 100) {
            mult.setError("De 1 a 100.");
            return;
        }
        mult.setError(null);
        String args = "xp-rate set " + n + (restart ? " restart" : "");
        if (restart) {
            a.confirm("XP x" + n + " e reiniciar?", "O servidor reinicia agora: os jogadores são desconectados (o jogo "
                    + "salva antes).", "Reiniciar", true, () -> ctl("XP x" + n, args, 240, null));
        } else {
            ctl("XP x" + n, args, 30, null);
        }
    }

    // client pair guard: config.lua chaosClientPair = the sprite pair the shipped client is on (chaos-ctl.sh client-pair)
    private void buildClientPair() {
        MaterialCardView c = ui.titledCard("Par do cliente");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text("Toque em Ver para ler o config.lua");
        b.addView(now);
        b.addView(ui.help("O par de sprites (dat/spr) do cliente que os jogadores baixam. Itens que precisam de um par "
                + "mais novo esperam: Atualizar servidor os pula com um aviso até este número chegar lá. Grave só "
                + "depois de publicar o cliente novo. Não desce."), ui.gap(4));
        TextInputLayout pair = ui.field("Par", "1 a 999, ex.: 56.", "", InputType.TYPE_CLASS_NUMBER);
        b.addView(pair, ui.gap(8));
        MaterialButton see = ui.secondary("Ver", R.drawable.ic_refresh);
        see.setOnClickListener(v -> a.ctlAction("client-pair show", 30, f -> {
            if (!f.ok) {
                result.show("Par do cliente", f);
                return;
            }
            String n = "";
            for (String line : f.raw.split("\n")) {
                if (line.startsWith("chaosClientPair=")) {
                    n = line.substring(16).trim();
                }
            }
            now.setText("Agora: " + (n.isEmpty() || n.equals("missing") ? "sem registro" : "par " + n));
        }));
        MaterialButton save = ui.secondary("Gravar", 0);
        save.setOnClickListener(v -> {
            int n = UpdateInfo.num(Ui.value(pair));
            if (n < 1 || n > 999) {
                pair.setError("De 1 a 999.");
                return;
            }
            pair.setError(null);
            a.confirm("Gravar o par " + n + "?", "Só se o cliente publicado já está no par " + n + ". Depois rode "
                    + "Atualizar servidor para instalar os itens que esperavam.", "Gravar", false,
                    () -> ctl("Par do cliente " + n, "client-pair set " + n, 30, null));
        });
        b.addView(ui.evenRow(see, save), ui.gap(8));
        add(c, 0).mirror(now);
    }

    // the sprite pair keys of the login server (O827, chaos-ctl.sh pair-key-install N | pair-key-status; engine patch 0098):
    // the key goes on stdin, stays on the VPS only (/etc/chaos/pair_keys/N, mode 600) and is never shown back
    private void buildPairKey() {
        MaterialCardView c = ui.titledCard("Chave das sprites");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("O cliente publicado traz as sprites cifradas; o servidor de login entrega a chave do par só a "
                + "um cliente oficial, depois do login. Grave aqui a chave do par antes de publicar o cliente desse par "
                + "(64 dígitos hex, gerada na máquina do build). Só a impressão digital aparece de volta. Trocar a chave de "
                + "um par que já tem outra é pela VPS (--replace). Proteções do cliente mostra o que o cliente "
                + "publicado liga (antidepurador, trava do processo, marca da versão) e a Play Integrity do servidor. "
                + "docs/ADMIN_APP.md"), ui.gap(4));
        TextInputLayout pair = ui.field("Par", "1 a 65535, ex.: 93.", "", InputType.TYPE_CLASS_NUMBER);
        b.addView(pair, ui.gap(8));
        TextInputLayout key = ui.field("Chave do par", "64 dígitos hex.", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        b.addView(key, ui.gap(8));
        MaterialButton see = ui.secondary("Ver chaves", R.drawable.ic_refresh);
        see.setOnClickListener(v -> ctl("Chaves das sprites", "pair-key-status", 30, null));
        MaterialButton save = ui.secondary("Gravar chave", R.drawable.ic_save);
        save.setOnClickListener(v -> {
            int n = UpdateInfo.num(Ui.value(pair));
            if (n < 1 || n > 65535) {
                pair.setError("De 1 a 65535.");
                return;
            }
            pair.setError(null);
            String k = Ui.value(key).replaceAll("\\s", "");
            if (!k.matches("[0-9a-fA-F]{64}")) {
                key.setError("64 dígitos hex.");
                return;
            }
            key.setError(null);
            String cmd = "pair-key-install " + n;
            a.confirm("Gravar a chave do par " + n + "?", "A chave vai pelo SSH e fica só na VPS. O servidor de login passa "
                    + "a entregá-la no próximo login, sem reiniciar.", "Gravar", false, () -> {
                        if (!a.store.configured()) {
                            a.snack("Configure o servidor na aba Config.", false);
                            return;
                        }
                        result.running("Chave do par " + n);
                        a.ctlAction(cmd, 60, k + "\n", f -> {
                            result.show("Chave do par " + n, f);
                            a.snack("Chave do par " + n + ": " + (f.ok ? "gravada" : f.title), f.ok);
                            if (f.ok && key.getEditText() != null) {
                                key.getEditText().setText("");
                            }
                        });
                    });
        });
        b.addView(ui.evenRow(see, save), ui.gap(8));
        // O828: what the published client build says about its protections and the server's Play Integrity switch
        MaterialButton hard = ui.secondary("Proteções do cliente", R.drawable.ic_refresh);
        hard.setOnClickListener(v -> ctl("Proteções do cliente", "hardening-status", 30, null));
        b.addView(hard, ui.gap(8));
        add(c, 0);
    }

    // beta test mode: lifts the weekly / daily gameplay limits for testers, never the store's (chaos-ctl.sh beta-mode)
    private void buildBeta() {
        MaterialCardView c = ui.titledCard("Modo beta (testes)");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text("Toque em Ver para ler o estado");
        b.addView(now);
        b.addView(ui.help("Ligado: sem os limites semanais e diários do jogo (trava do raide e do chefe da guilda, "
                + "tarefas de caça, ofertas semanais do Candlemarks e das facções, teto de honra e da comunidade, "
                + "espera das masmorras). Os limites da loja (dinheiro real, ex.: Poção de XP em dobro) continuam. "
                + "Vale no próximo reinício, ou já com reiniciar."), ui.gap(4));
        MaterialButton see = ui.secondary("Ver", R.drawable.ic_refresh);
        see.setOnClickListener(v -> a.ctlAction("beta-mode status", 30, f -> {
            if (!f.ok) {
                result.show("Modo beta", f);
                return;
            }
            String state = f.raw.contains("beta_mode=on") ? "ligado" : f.raw.contains("beta_mode=off") ? "desligado" : "?";
            now.setText("Agora (arquivo do servidor): " + state);
        }));
        MaterialButton on = ui.secondary("Ligar (próximo reinício)", 0);
        on.setOnClickListener(v -> ctl("Modo beta ligado", "beta-mode on", 30, null));
        MaterialButton off = ui.secondary("Desligar (próximo reinício)", 0);
        off.setOnClickListener(v -> ctl("Modo beta desligado", "beta-mode off", 30, null));
        MaterialButton onNow = ui.danger("Ligar e reiniciar", 0);
        onNow.setOnClickListener(v -> a.confirm("Ligar o modo beta e reiniciar?", "O servidor reinicia agora: os "
                + "jogadores são desconectados (o jogo salva antes).", "Reiniciar", true,
                () -> ctl("Modo beta ligado", "beta-mode on restart", 240, null)));
        MaterialButton offNow = ui.danger("Desligar e reiniciar", 0);
        offNow.setOnClickListener(v -> a.confirm("Desligar o modo beta e reiniciar?", "O servidor reinicia agora: os "
                + "jogadores são desconectados (o jogo salva antes).", "Reiniciar", true,
                () -> ctl("Modo beta desligado", "beta-mode off restart", 240, null)));
        b.addView(see, ui.gap(8));
        b.addView(ui.evenRow(on, off), ui.gap(4));
        b.addView(ui.evenRow(onNow, offNow), ui.gap(4));
        add(c, 0).mirror(now).more(onNow, offNow);
    }

    // the login-screen services (port 8090): the Python program (default) or the Rust port, opt-in
    // (chaos-ctl.sh clientservices-impl; server/README.md "Rust services (O153)")
    private void buildClientServicesImpl() {
        MaterialCardView c = ui.titledCard("Serviços da tela de login (Rust)");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text("Toque em Ver para ler o estado");
        b.addView(now);
        b.addView(ui.help("Quem responde a porta 8090 da tela de login (criatura do dia, eventos, jogadores online): "
                + "o programa em Python (padrão) ou a versão em Rust. Ligar o Rust compila no servidor (precisa do "
                + "cargo; leva alguns minutos), troca o serviço e reinicia só ele; se a compilação falhar nada muda, "
                + "e se o serviço não subir volta sozinho para o Python. O jogo não reinicia. Atualizar servidor "
                + "recompila enquanto o Rust estiver ligado."), ui.gap(4));
        MaterialButton see = ui.secondary("Ver", R.drawable.ic_refresh);
        see.setOnClickListener(v -> a.ctlAction("clientservices-impl status", 30, f -> {
            if (!f.ok) {
                result.show("Serviços da tela de login", f);
                return;
            }
            String state = f.raw.contains("clientservices_impl=rust") ? "Rust" : f.raw.contains(
                    "clientservices_impl=python") ? "Python (padrão)" : "?";
            now.setText("Agora: " + state + (f.raw.contains("binary=present") ? " (binário instalado)" : ""));
        }));
        MaterialButton rust = ui.secondary("Ligar Rust", 0);
        rust.setOnClickListener(v -> a.confirm("Ligar o Rust?", "Compila no servidor e reinicia o serviço da tela de "
                + "login (alguns segundos fora do ar). O jogo não reinicia.", "Ligar", false,
                () -> ctl("Rust ligado", "clientservices-impl rust", 900, null)));
        MaterialButton py = ui.secondary("Voltar ao Python", 0);
        py.setOnClickListener(v -> ctl("Python ligado", "clientservices-impl python", 60, null));
        b.addView(see, ui.gap(8));
        b.addView(ui.evenRow(rust, py), ui.gap(4));
        add(c, 0).mirror(now);
    }

    /** A Public Hostname of the tunnel: letters, digits, dots and hyphens, at least one dot (goes on a command line). */
    static boolean validTunnelHost(String h) {
        return h != null && h.length() <= 253
                && h.matches("[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+");
    }

    // O826: the game through Cloudflare over a WebSocket (chaos-ctl.sh cf-tunnel-setup / cf-tunnel-status /
    // cf-tunnel-firewall, wsbridge); the tunnel token goes on stdin, never on the command line
    private void buildCfTunnel() {
        MaterialCardView c = ui.titledCard("Túnel Cloudflare");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text("Toque em Ver para ler o estado");
        b.addView(now);
        b.addView(ui.help("O jogo pela Cloudflare (WebSocket): o IP da VPS fica escondido. Na Cloudflare: Zero Trust > "
                + "Networks > Tunnels > crie o túnel, copie o token (o texto longo que começa com eyJ) e, em Public "
                + "Hostname, ligue o endereço (ex.: play.seudominio.com) a http://127.0.0.1:8099. Aqui: cole o endereço "
                + "e o token e toque em Configurar (instala o cloudflared, compila a ponte e liga os dois). O token vai "
                + "pelo SSH, nunca na linha de comando. Depois: Ver (borda = ok) e Fechar portas. Reinicie o jogo uma "
                + "vez para ele aceitar a ponte."), ui.gap(4));
        TextInputLayout host = ui.field("Endereço do jogo", "Ex.: play.seudominio.com", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS | InputType.TYPE_TEXT_VARIATION_URI);
        TextInputLayout token = ui.field("Token do túnel", "Vazio mantém o token salvo.", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        b.addView(host, ui.gap(8));
        b.addView(token, ui.gap(4));
        MaterialButton see = ui.secondary("Ver", R.drawable.ic_refresh);
        see.setOnClickListener(v -> a.ctlAction("cf-tunnel-status", 60, f -> {
            if (!f.ok) {
                result.show("Túnel Cloudflare", f);
                return;
            }
            String raw = f.raw;
            now.setText("Túnel: " + (raw.contains("cf_tunnel=active") ? "ligado" : "desligado")
                    + " · Ponte: " + (raw.contains("wsbridge=active") ? "ligada" : "desligada")
                    + " · Borda: " + (raw.contains("edge=ok") ? "ok" : "sem resposta")
                    + " · Portas: " + (raw.contains("firewall=open") ? "abertas" : "fechadas")
                    + (raw.contains("proxy_trusted=no") ? " · falta liberar a ponte (Ligar ponte)" : ""));
            result.show("Túnel Cloudflare", f);
        }));
        MaterialButton setup = ui.secondary("Configurar", 0);
        setup.setOnClickListener(v -> {
            String h = Ui.value(host).trim().toLowerCase(java.util.Locale.ROOT);
            String t = Ui.value(token).trim();
            if (!validTunnelHost(h)) {
                host.setError("Um endereço como play.seudominio.com.");
                return;
            }
            host.setError(null);
            if (!t.isEmpty() && !t.startsWith("eyJ")) {
                token.setError("Cole o token inteiro (começa com eyJ).");
                return;
            }
            token.setError(null);
            if (!a.store.configured()) {
                a.snack("Configure o servidor na aba Config.", false);
                return;
            }
            a.confirm("Configurar o túnel?", "Instala o cloudflared, compila a ponte (alguns minutos) e liga o túnel "
                    + "para " + h + ". Quem joga por IP continua jogando até você fechar as portas.", "Configurar", false,
                    () -> {
                        result.running("Túnel Cloudflare");
                        a.ctlAction("cf-tunnel-setup " + h, 1200, t + "\n", f -> {
                            result.show("Túnel Cloudflare", f);
                            a.snack("Túnel Cloudflare: " + (f.ok ? "ligado" : f.title), f.ok);
                            if (f.ok) {
                                Ui.setValue(token, "");
                            }
                        });
                    });
        });
        MaterialButton bridge = ui.secondary("Ligar ponte", 0);
        bridge.setOnClickListener(v -> ctl("Ponte ligada", "wsbridge start", 1200, null));
        MaterialButton bridgeOff = ui.secondary("Desligar ponte", 0);
        bridgeOff.setOnClickListener(v -> a.confirm("Desligar a ponte?", "Quem joga pela Cloudflare cai e não entra até "
                + "você ligar de novo.", "Desligar", true, () -> ctl("Ponte desligada", "wsbridge stop", 60, null)));
        MaterialButton rebuild = ui.secondary("Recompilar ponte", 0);
        rebuild.setOnClickListener(v -> a.confirm("Recompilar a ponte?", "Compila de novo (alguns minutos) e reinicia a "
                + "ponte: quem joga pela Cloudflare entra de novo.", "Recompilar", false,
                () -> ctl("Ponte recompilada", "wsbridge build", 1200, null)));
        MaterialButton close = ui.secondary("Fechar portas", 0);
        close.setOnClickListener(v -> a.confirm("Fechar as portas 7171 e 7172?", "Só depois de Ver mostrar Borda: ok e "
                + "do cliente novo estar com os jogadores: quem joga por IP não entra mais. O SSH (este app) e o site "
                + "continuam abertos.", "Fechar", true,
                () -> ctl("Portas fechadas", "cf-tunnel-firewall on", 300, null)));
        b.addView(see, ui.gap(8));
        b.addView(ui.evenRow(setup, close), ui.gap(4));
        b.addView(ui.evenRow(bridge, bridgeOff), ui.gap(4));
        b.addView(rebuild, ui.gap(4));
        add(c, 0).mirror(now);
    }

    // O1137: the website behind Cloudflare's proxy (chaos-ctl.sh site-cloudflare): Apache reads the visitor's own address
    private void buildSiteCloudflare() {
        MaterialCardView c = ui.titledCard("Site pela Cloudflare");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text("Toque em Ver para ler o estado");
        b.addView(now);
        b.addView(ui.help("Com a nuvem laranja, o site vê o endereço da Cloudflare no lugar do visitante, e o limite de "
                + "tentativas de login passa a valer para todos juntos. Ligar corrige isso no Apache. Ligue aqui "
                + "primeiro e só depois ative a nuvem laranja no domínio e no www, com SSL em Full (strict). Não mexe "
                + "no firewall, no SSH nem no jogo."), ui.gap(4));
        MaterialButton see = ui.secondary("Ver", R.drawable.ic_refresh);
        see.setOnClickListener(v -> siteCloudflare("status", 60, now));
        MaterialButton on = ui.secondary("Ligar", 0);
        on.setOnClickListener(v -> a.confirm("Preparar o site para a Cloudflare?", "O Apache passa a aceitar o endereço do "
                + "visitante informado pela Cloudflare, e só por ela. A configuração é testada antes; o site continua "
                + "no ar.", "Ligar", false, () -> siteCloudflare("on", 120, now)));
        MaterialButton off = ui.secondary("Desligar", 0);
        off.setOnClickListener(v -> a.confirm("Desligar?", "Só depois de tirar a nuvem laranja do domínio: com ela ligada, "
                + "o limite de login passa a contar todos os visitantes como um só.", "Desligar", true,
                () -> siteCloudflare("off", 120, now)));
        b.addView(see, ui.gap(8));
        b.addView(ui.evenRow(on, off), ui.gap(4));
        add(c, 0).mirror(now);
    }

    private void siteCloudflare(String sub, int seconds, TextView now) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        a.ctlAction("site-cloudflare " + sub, seconds, f -> {
            if (f.ok) {
                now.setText("Apache: " + (f.raw.contains("setting=on") ? "preparado" : "sem o ajuste") + " · Nuvem laranja: "
                        + (f.raw.contains("proxied=yes") ? "ligada" : f.raw.contains("proxied=no\n")
                        || f.raw.trim().endsWith("proxied=no") ? "desligada" : "sem resposta"));
            }
            result.show("Site pela Cloudflare", f);
        });
    }

    // the scheduled mini-events (chaos-ctl.sh minievent-status, O829, server/README.md "Scheduled mini-events (O829)"): read only; a start,
    // a stop or the next kind is the in-game staff command /minievent
    private void buildMiniEvents() {
        MaterialCardView c = ui.titledCard("Mini-eventos");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("Eventos curtos de 10 a 20 minutos em horários fixos (Brasília): 08:00, 10:00, 12:00, 13:00, 14:00, 16:00, 17:00, 23:00 e 00:00. "
                + "Mostra o evento de agora (fase, fim, inscritos) e os próximos. Para começar, parar ou escolher o próximo, use no jogo "
                + "/minievent start TIPO, /minievent stop ou /minievent next TIPO (staff)."));
        MaterialButton status = ui.primary("Estado", R.drawable.ic_refresh);
        status.setOnClickListener(v -> ctl("Mini-eventos", "minievent-status", 30, null));
        b.addView(status, ui.gap(8));
        add(c, R.drawable.ic_refresh);
    }

    // accounts: the password goes on stdin, never on the command line (chaos-ctl.sh account-create / account-password)
    private void buildAccounts() {
        MaterialCardView c = ui.titledCard("Contas");
        LinearLayout b = Ui.body(c);
        TextInputLayout name = ui.field("Conta", "3 a 32 letras ou números.", "", InputType.TYPE_CLASS_TEXT
                | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        TextInputLayout pass = ui.field("Senha", "6 a 64 caracteres. Vai pelo SSH, nunca na linha de comando.", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        b.addView(name);
        b.addView(pass, ui.gap(8));
        if (pass.getEditText() != null) {
            // the window is FLAG_SECURE while the password field is in focus or holds text
            final android.widget.EditText pe = pass.getEditText();
            pe.setOnFocusChangeListener((v, focus) -> a.secret("account-pass", focus || pe.length() > 0));
            pe.addTextChangedListener(new android.text.TextWatcher() {
                @Override
                public void beforeTextChanged(CharSequence s, int st, int c, int af) {
                }

                @Override
                public void onTextChanged(CharSequence s, int st, int b4, int c) {
                }

                @Override
                public void afterTextChanged(android.text.Editable e) {
                    a.secret("account-pass", pe.hasFocus() || e.length() > 0);
                }
            });
        }
        MaterialButton create = ui.primary("Criar conta", 0);
        create.setOnClickListener(v -> account("account-create", "Criar conta", name, pass));
        MaterialButton change = ui.secondary("Trocar senha", 0);
        change.setOnClickListener(v -> account("account-password", "Trocar senha", name, pass));
        b.addView(ui.evenRow(create, change), ui.gap(8));
        b.addView(ui.help("Chaos Coins e grupo (GM): Painel do jogo > Store > Give Chaos Coins e Players > Set group."),
                ui.gap(8));
        // O765: chaos-ctl.sh gm-set NAME GROUP (the character offline; also when no admin character exists yet)
        TextInputLayout gmName = ui.field("Personagem", "Precisa estar offline.", "", InputType.TYPE_CLASS_TEXT
                | InputType.TYPE_TEXT_FLAG_CAP_WORDS | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        TextInputLayout gmGroup = ui.field("Grupo", "1 jogador, 2 tutor, 3 tutor sênior, 4 GM, 5 CM, 6 god.", "",
                InputType.TYPE_CLASS_NUMBER);
        b.addView(ui.evenRow(gmName, gmGroup), ui.gap(8));
        MaterialButton gm = ui.secondary("Direitos de staff", R.drawable.ic_key);
        gm.setOnClickListener(v -> {
            String n = Ui.value(gmName);
            int g = UpdateInfo.num(Ui.value(gmGroup));
            if (!StaffInfo.validName(n)) {
                gmName.setError("Nome de personagem (3 a 29 letras).");
                return;
            }
            gmName.setError(null);
            String cmd = StaffInfo.gmSet(n, g);
            if (cmd == null) {
                gmGroup.setError("De 1 a 6.");
                return;
            }
            gmGroup.setError(null);
            a.confirm("Grupo " + g + " (" + StaffInfo.group(g) + ") para " + n + "?", "Muda o grupo do personagem e o tipo "
                    + "da conta dele para " + g + ". Ele precisa estar offline; vale no próximo login. 1 tira os direitos.",
                    "Gravar", g >= 4, () -> ctl("Direitos de " + n, cmd, 60, null));
        });
        MaterialButton voc = ui.flat("Classes (ids)", 0);
        voc.setOnClickListener(v -> ctl("Classes", "vocations", 30, null));
        b.addView(ui.evenRow(gm, voc), ui.gap(8));
        b.addView(ui.help("Direitos de staff serve também quando ainda não existe personagem admin (o Painel do jogo "
                + "precisa de um)."), ui.gap(4));
        add(c, R.drawable.ic_key).more((View) gmName.getParent(), gm, voc);
    }

    private void account(String cmd, String label, TextInputLayout name, TextInputLayout pass) {
        String n = Ui.value(name);
        String p = pass.getEditText() == null ? "" : pass.getEditText().getText().toString();
        if (!n.matches("[A-Za-z0-9]{3,32}")) {
            name.setError("3 a 32 letras ou números.");
            return;
        }
        name.setError(null);
        if (p.length() < 6 || p.length() > 64 || p.contains("\n")) {
            pass.setError("6 a 64 caracteres.");
            return;
        }
        pass.setError(null);
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(label + " " + n);
        a.ctlAction(cmd + " " + n, 40, p + "\n", f -> {
            result.show(label + " " + n, f);
            a.snack(label + ": " + (f.ok ? "feito" : f.title), f.ok);
            if (f.ok) {
                Ui.setValue(pass, "");
            }
        });
    }

    // Discord announcements (chaos-ctl.sh discord-set / -enable / -disable / -test / -status; docs/LAUNCH.md "Discord
    // announcements"). A webhook URL is a password: it goes on stdin of discord-set, never on a command line, and the
    // fields are emptied after saving.
    private void buildDiscord() {
        MaterialCardView c = ui.titledCard("Discord (anúncios do jogo)");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text(DiscordInfo.summary(""));
        b.addView(now);
        b.addView(ui.help("Crie um webhook por canal no Discord: Configurações do servidor > Integrações > Webhooks > "
                + "Novo webhook > Copiar URL de Webhook. Cole aqui e toque em Salvar. A URL é uma senha: quem a tem "
                + "posta no canal. Ela vai pelo SSH, fica só na VPS e o app não a mostra de volta. Um webhook só, no "
                + "canal Padrão, já serve para todos. Depois toque em Ativar e em Testar."), ui.gap(4));
        final Map<String, TextInputLayout> fields = new LinkedHashMap<>();
        final List<View> setup = new ArrayList<>(); // O798: the webhook fields go behind Mais
        for (Map.Entry<String, String> e : DiscordInfo.CHANNELS.entrySet()) {
            final String ch = e.getKey();
            TextInputLayout f = ui.field(e.getValue(), "Cole a URL do webhook. Vazio + Salvar remove.", "",
                    InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
                            | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            fields.put(ch, f);
            final android.widget.EditText pe = f.getEditText();
            if (pe != null) {
                // the window is FLAG_SECURE while a webhook field is in focus or holds text
                final String key = "discord-" + ch;
                pe.setOnFocusChangeListener((v, focus) -> a.secret(key, focus || pe.length() > 0));
                pe.addTextChangedListener(new TextWatcher() {
                    @Override
                    public void beforeTextChanged(CharSequence s, int st, int cnt, int af) {
                    }

                    @Override
                    public void onTextChanged(CharSequence s, int st, int bf, int cnt) {
                    }

                    @Override
                    public void afterTextChanged(Editable ed) {
                        a.secret(key, pe.hasFocus() || ed.length() > 0);
                    }
                });
            }
            MaterialButton save = ui.secondary("Salvar", 0);
            save.setOnClickListener(v -> discordSave(ch, e.getValue(), f, now, fields));
            b.addView(f, ui.gap(8));
            b.addView(save, ui.gap(2));
            setup.add(f);
            setup.add(save);
        }
        MaterialButton on = ui.primary("Ativar", 0);
        on.setOnClickListener(v -> discordCtl("Discord ativado", "discord-enable", 90, now, fields));
        MaterialButton off = ui.danger("Desativar", 0);
        off.setOnClickListener(v -> a.confirm("Desativar os anúncios no Discord?", "O jogo continua anotando os "
                + "anúncios, mas nada é postado até você ativar de novo. Os webhooks salvos ficam.", "Desativar", true,
                () -> discordCtl("Discord desativado", "discord-disable", 60, now, fields)));
        b.addView(ui.evenRow(on, off), ui.gap(12));
        MaterialButton test = ui.secondary("Testar", 0);
        test.setOnClickListener(v -> a.confirm("Mandar mensagem de teste?", "Posta \"Cinders of Chaos: teste do webhook "
                + "...\" em cada canal que tem webhook salvo. Resultado 204 = funcionou.", "Testar", false,
                () -> discordCtl("Teste do Discord", "discord-test all", 150, now, fields)));
        MaterialButton status = ui.secondary("Atualizar status", R.drawable.ic_refresh);
        status.setOnClickListener(v -> discordStatus(now, fields, true));
        b.addView(ui.evenRow(test, status), ui.gap(4));
        setup.add(off);
        add(c, R.drawable.ic_send).mirror(now).more(setup.toArray(new View[0]));
    }

    // Discord bot for bug reports and patch notes (chaos-ctl.sh discord-bot, server/deploy/discord_bot/README.md). The token
    // and the API key are passwords: each goes on stdin of discord-bot set, never on a command line, and the field is
    // emptied after saving.
    private void buildDiscordBot() {
        MaterialCardView c = ui.titledCard("Bot do Discord (bugs e patch notes)");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("Lê os canais de bugs e de sugestões, classifica com o Claude e avisa você. Ordem: Instalar, "
                + "salvar os cinco valores obrigatórios abaixo, Iniciar. Os dois primeiros são senhas: vão pelo SSH, ficam só na VPS (arquivo "
                + "/etc/chaos/discord-bot.env, modo 600) e o app não os mostra de volta. Passo a passo: "
                + "server/deploy/discord_bot/README.md."));
        MaterialButton install = ui.primary("Instalar ou atualizar", 0);
        install.setOnClickListener(v -> a.confirm("Instalar o bot do Discord?", "Cria o usuário chaosbot, o virtualenv e "
                + "instala as bibliotecas (alguns minutos). Pode rodar de novo para atualizar o código: se o bot "
                + "estiver ligado, reinicia.", "Instalar", false,
                () -> ctl("Bot do Discord: instalar", "discord-bot install", 600, null)));
        b.addView(install, ui.gap(8));
        final Map<String, String> keys = new LinkedHashMap<>();
        keys.put("DISCORD_TOKEN", "Token do bot (senha)");
        keys.put("ANTHROPIC_API_KEY", "Chave da API da Anthropic (senha)");
        keys.put("DISCORD_OWNER_ID", "Seu id de usuário no Discord");
        keys.put("DISCORD_BUGS_CHANNEL_ID", "Id do canal de bugs");
        keys.put("DISCORD_SUGGESTIONS_CHANNEL_ID", "Id do canal de sugestões (opcional: o bot acha pelo nome)");
        keys.put("DISCORD_PATCH_CHANNEL_ID", "Id do canal de patch notes");
        keys.put("DISCORD_GUILD_ID", "Id do servidor (comandos aparecem na hora)");
        // O951: link e logo dos patch notes; Instalar já copia do ajuste do site, aqui só para trocar
        keys.put("DISCORD_BOT_SITE_URL", "Endereço do site (https, link e logo dos patch notes)");
        final List<View> setup = new ArrayList<>(); // O798: install and the values go behind Mais
        setup.add(install);
        for (Map.Entry<String, String> e : keys.entrySet()) {
            final String key = e.getKey();
            final boolean secret = key.equals("DISCORD_TOKEN") || key.equals("ANTHROPIC_API_KEY");
            TextInputLayout f = ui.field(e.getValue(), "Cole o valor. Vazio + Salvar remove.", "",
                    secret ? InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
                            | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
                            : key.equals("DISCORD_BOT_SITE_URL") ? InputType.TYPE_CLASS_TEXT
                            | InputType.TYPE_TEXT_VARIATION_URI : InputType.TYPE_CLASS_NUMBER);
            final android.widget.EditText pe = f.getEditText();
            if (pe != null && secret) {
                final String skey = "discordbot-" + key;
                pe.setOnFocusChangeListener((v, focus) -> a.secret(skey, focus || pe.length() > 0));
                pe.addTextChangedListener(new TextWatcher() {
                    @Override
                    public void beforeTextChanged(CharSequence s, int st, int cnt, int af) {
                    }

                    @Override
                    public void onTextChanged(CharSequence s, int st, int bf, int cnt) {
                    }

                    @Override
                    public void afterTextChanged(Editable ed) {
                        a.secret(skey, pe.hasFocus() || ed.length() > 0);
                    }
                });
            }
            MaterialButton save = ui.secondary("Salvar", 0);
            save.setOnClickListener(v -> {
                if (!a.store.configured()) {
                    a.snack("Configure o servidor na aba Config.", false);
                    return;
                }
                String value = Ui.value(f).trim();
                result.running("Bot do Discord: " + e.getValue());
                a.ctlAction("discord-bot set " + key, 40, value + "\n", r -> {
                    result.show("Bot do Discord", r);
                    a.snack(e.getValue() + ": " + (r.ok ? (value.isEmpty() ? "removido" : "salvo") : r.title), r.ok);
                    if (r.ok) {
                        Ui.setValue(f, "");
                    }
                });
            });
            b.addView(f, ui.gap(8));
            b.addView(save, ui.gap(2));
            setup.add(f);
            setup.add(save);
        }
        // O385: the patch notes after a server update (DISCORD_BOT_PATCH_AUTO); one choice, the bot restarts with it
        b.addView(ui.help("Patch notes automáticas depois de cada atualização do servidor: Publicar (padrão) posta sozinho no "
                + "canal e avisa você. Prévia manda a prévia para você no Discord, com Publicar, Editar e Cancelar. "
                + "Desligado: só com /patch gerar."), ui.gap(12));
        final String[][] autoModes = {{"preview", "Prévia"}, {"publish", "Publicar"}, {"off", "Desligado"}};
        MaterialButton[] autoButtons = new MaterialButton[autoModes.length];
        for (int i = 0; i < autoModes.length; i++) {
            final String mode = autoModes[i][0];
            final String label = autoModes[i][1];
            autoButtons[i] = ui.secondary(label, 0);
            autoButtons[i].setOnClickListener(v -> {
                if (!a.store.configured()) {
                    a.snack("Configure o servidor na aba Config.", false);
                    return;
                }
                result.running("Bot do Discord: patch automático " + label);
                a.ctlAction("discord-bot set DISCORD_BOT_PATCH_AUTO", 40, mode + "\n", r -> {
                    result.show("Bot do Discord", r);
                    a.snack("Patch automático: " + (r.ok ? label : r.title), r.ok);
                });
            });
        }
        b.addView(ui.evenRow(autoButtons), ui.gap(4));
        setup.add((View) autoButtons[0].getParent());
        MaterialButton start = ui.primary("Iniciar", R.drawable.ic_play);
        start.setOnClickListener(v -> ctl("Bot do Discord: iniciar", "discord-bot start", 60, null));
        MaterialButton restart = ui.secondary("Reiniciar", R.drawable.ic_refresh);
        restart.setOnClickListener(v -> ctl("Bot do Discord: reiniciar", "discord-bot restart", 60, null));
        b.addView(ui.evenRow(start, restart), ui.gap(12));
        MaterialButton status = ui.secondary("Estado", R.drawable.ic_refresh);
        status.setOnClickListener(v -> ctl("Bot do Discord: estado", "discord-bot status", 40, null));
        MaterialButton logs = ui.secondary("Logs", 0);
        logs.setOnClickListener(v -> ctl("Bot do Discord: logs", "discord-bot logs 80", 40, null));
        b.addView(ui.evenRow(status, logs), ui.gap(4));
        MaterialButton notes = ui.secondary("Levar patch notes ao jogo", 0);
        notes.setOnClickListener(v -> ctl("Bot do Discord: patch notes", "discord-bot patchnotes", 60, null));
        MaterialButton stop = ui.danger("Parar", R.drawable.ic_stop);
        stop.setOnClickListener(v -> a.confirm("Parar o bot do Discord?", "Ele para de ler o canal de bugs e de mandar o "
                + "resumo diário até você iniciar de novo. Os bugs ficam salvos.", "Parar", true,
                () -> ctl("Bot do Discord: parar", "discord-bot stop", 60, null)));
        b.addView(ui.evenRow(notes, stop), ui.gap(4));
        add(c, 0).more(setup.toArray(new View[0]));
    }

    // Ember, the AI that answers in the game's Help channel (chaos-ctl.sh help-ai, server/README.md "Help channel
    // assistant"). The key is a password: stdin of help-ai set-key only, the field is emptied after saving.
    private void buildHelpAi() {
        MaterialCardView c = ui.titledCard("Ember, a IA do canal Help");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("Responde dúvidas dos jogadores no canal Help do jogo, com os dados da wiki do jogo. Cada jogador "
                + "pode perguntar de novo depois de 30 segundos. Usa a API paga da Anthropic, com teto de US$ 20 por mês. "
                + "Estado mostra o gasto do mês."));
        MaterialButton on = ui.primary("Ligar", R.drawable.ic_play);
        on.setOnClickListener(v -> a.confirm("Ligar a IA do canal Help?", "Usa a chave salva aqui ou, se não houver, a do "
                + "bot do Discord. Na primeira vez instala a biblioteca (alguns minutos). Não reinicia o jogo.", "Ligar",
                false, () -> ctl("Ember: ligar", "help-ai on", 600, null)));
        MaterialButton off = ui.danger("Desligar", R.drawable.ic_stop);
        off.setOnClickListener(v -> a.confirm("Desligar a IA do canal Help?", "O canal Help segue funcionando sem ela. A "
                + "chave fica salva.", "Desligar", true, () -> ctl("Ember: desligar", "help-ai off", 60, null)));
        b.addView(ui.evenRow(on, off), ui.gap(8));
        MaterialButton status = ui.secondary("Estado", R.drawable.ic_refresh);
        status.setOnClickListener(v -> ctl("Ember: estado", "help-ai status", 40, null));
        MaterialButton logs = ui.secondary("Logs", 0);
        logs.setOnClickListener(v -> ctl("Ember: logs", "help-ai logs 80", 40, null));
        b.addView(ui.evenRow(status, logs), ui.gap(4));
        TextInputLayout f = ui.field("Chave da API da Anthropic (senha)", "Só se o bot do Discord não tiver chave. Vazio + "
                + "Salvar remove.", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
                | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        final android.widget.EditText pe = f.getEditText();
        if (pe != null) {
            pe.setOnFocusChangeListener((v, focus) -> a.secret("helpai-key", focus || pe.length() > 0));
            pe.addTextChangedListener(new TextWatcher() {
                @Override
                public void beforeTextChanged(CharSequence s, int st, int cnt, int af) {
                }

                @Override
                public void onTextChanged(CharSequence s, int st, int bf, int cnt) {
                }

                @Override
                public void afterTextChanged(Editable ed) {
                    a.secret("helpai-key", pe.hasFocus() || ed.length() > 0);
                }
            });
        }
        MaterialButton save = ui.secondary("Salvar chave", 0);
        save.setOnClickListener(v -> {
            if (!a.store.configured()) {
                a.snack("Configure o servidor na aba Config.", false);
                return;
            }
            String value = Ui.value(f).trim();
            result.running("Ember: chave da API");
            a.ctlAction("help-ai set-key", 60, value + "\n", r -> {
                result.show("Ember: chave da API", r);
                a.snack("Chave da API: " + (r.ok ? (value.isEmpty() ? "removida" : "salva") : r.title), r.ok);
                if (r.ok) {
                    Ui.setValue(f, "");
                }
            });
        });
        b.addView(f, ui.gap(8));
        b.addView(save, ui.gap(2));
        add(c, 0).more(f, save);
    }

    private void discordSave(String ch, String label, TextInputLayout field, TextView now, Map<String, TextInputLayout> fields) {
        String url = field.getEditText() == null ? "" : field.getEditText().getText().toString().trim();
        if (!url.isEmpty() && !DiscordInfo.valid(url)) {
            field.setError("Não parece um webhook do Discord (https://discord.com/api/webhooks/ID/TOKEN).");
            return;
        }
        field.setError(null);
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        Runnable go = () -> {
            result.running("Discord: " + label);
            // the URL is the command's stdin: never on its command line
            a.ctlAction("discord-set " + ch, 40, url + "\n", f -> {
                result.show("Discord: " + label, f);
                a.snack(label + ": " + (f.ok ? (url.isEmpty() ? "removido" : "salvo") : f.title), f.ok);
                if (f.ok) {
                    Ui.setValue(field, "");
                    discordStatus(now, fields, false);
                }
            });
        };
        if (url.isEmpty()) {
            a.confirm("Remover o webhook de " + label + "?", "O canal deixa de receber anúncios (ou usa o Padrão).",
                    "Remover", true, go);
        } else {
            go.run();
        }
    }

    private void discordCtl(String what, String args, int timeout, TextView now, Map<String, TextInputLayout> fields) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, timeout, f -> {
            result.show(what, f);
            a.snack(what + ": " + (f.ok ? "feito" : f.title), f.ok);
            discordStatus(now, fields, false);
        });
    }

    /** discord-status: the summary line and the saved channels (their field hint shows the last digits of the id). */
    private void discordStatus(TextView now, Map<String, TextInputLayout> fields, boolean showResult) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        a.ctlAction("discord-status", 40, f -> {
            if (showResult || !f.ok) {
                result.show("Discord", f);
            }
            if (!f.ok) {
                return;
            }
            now.setText(DiscordInfo.summary(f.raw));
            for (Map.Entry<String, TextInputLayout> e : fields.entrySet()) {
                String end = DiscordInfo.idEnd(f.raw, e.getKey());
                e.getValue().setHelperText(end.isEmpty() ? "Sem webhook salvo. Cole a URL e toque em Salvar."
                        : "Salvo (final do id " + end + "). Cole outra URL para trocar; vazio + Salvar remove.");
            }
        });
    }

    // Donations (chaos-ctl.sh pay-status / pay-set / pay-test / pay-enable / pay-disable, O413; docs/PAYMENTS.md). Tokens
    // and secrets are passwords: each goes on stdin of pay-set, never on a command line, the field is emptied after saving
    // and pay-status only says whether a setting is saved.
    private void buildPayments() {
        MaterialCardView c = ui.titledCard("Pagamentos (doações)");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text(PayInfo.summary(""));
        b.addView(now);
        b.addView(ui.help("Pix pelo Mercado Pago e PayPal. Ordem: cole as chaves e toque em Salvar em cada campo, ligue "
                + "o Pix e o PayPal, cole os endereços de webhook abaixo nos painéis do Mercado Pago e do PayPal, toque em "
                + "Ativar worker e depois em Testar. PayPal: Sandbox primeiro, Live só com as chaves Live. Os valores "
                + "vão pelo SSH, ficam só na VPS (/etc/chaos/payments.env, modo 640) e o app não os mostra de volta. "
                + "Passo a passo: docs/PAYMENTS.md."), ui.gap(4));
        final Map<String, TextInputLayout> fields = new LinkedHashMap<>();
        final TextView[] hooks = new TextView[2];
        Runnable refresh = () -> payStatus(now, fields, hooks, false);
        final List<View> setup = new ArrayList<>(); // O798: keys, PayPal mode, category and webhook addresses behind Mais
        for (Map.Entry<String, String> e : PayInfo.FIELDS.entrySet()) {
            final String key = e.getKey();
            final boolean secret = PayInfo.secret(key);
            TextInputLayout f = ui.field(e.getValue(), "Cole o valor. Vazio + Salvar apaga.", "",
                    secret ? InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
                            | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
                            : InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            fields.put(key, f);
            final android.widget.EditText pe = f.getEditText();
            if (pe != null && secret) {
                // the window is FLAG_SECURE while a secret field is in focus or holds text
                final String skey = "pay-" + key;
                pe.setOnFocusChangeListener((v, focus) -> a.secret(skey, focus || pe.length() > 0));
                pe.addTextChangedListener(new TextWatcher() {
                    @Override
                    public void beforeTextChanged(CharSequence s, int st, int cnt, int af) {
                    }

                    @Override
                    public void onTextChanged(CharSequence s, int st, int bf, int cnt) {
                    }

                    @Override
                    public void afterTextChanged(Editable ed) {
                        a.secret(skey, pe.hasFocus() || ed.length() > 0);
                    }
                });
            }
            MaterialButton save = ui.secondary("Salvar", 0);
            save.setOnClickListener(v -> {
                String value = Ui.value(f).trim();
                if (!PayInfo.valid(key, value)) {
                    f.setError(PayInfo.hint(key));
                    return;
                }
                f.setError(null);
                Runnable go = () -> paySet(key, e.getValue(), value, f, refresh);
                if (value.isEmpty()) {
                    a.confirm("Apagar " + e.getValue() + "?", "O valor salvo na VPS fica vazio.", "Apagar", true, go);
                } else {
                    go.run();
                }
            });
            b.addView(f, ui.gap(8));
            b.addView(save, ui.gap(2));
            setup.add(f);
            setup.add(save);
        }
        // the choices: one tap each (pay-set NAME with the word on stdin)
        b.addView(ui.hint("Pix (Mercado Pago):"), ui.gap(12));
        MaterialButton pixOn = ui.secondary("Ligar Pix", 0);
        pixOn.setOnClickListener(v -> paySet("CHAOS_PAY_PIX_PROVIDER", "Pix", "mercadopago", null, refresh));
        MaterialButton pixOff = ui.secondary("Desligar Pix", 0);
        pixOff.setOnClickListener(v -> paySet("CHAOS_PAY_PIX_PROVIDER", "Pix", "off", null, refresh));
        b.addView(ui.evenRow(pixOn, pixOff), ui.gap(4));
        b.addView(ui.hint("PayPal:"), ui.gap(8));
        MaterialButton ppOn = ui.secondary("Ligar PayPal", 0);
        ppOn.setOnClickListener(v -> paySet("CHAOS_PAY_PAYPAL_PROVIDER", "PayPal", "paypal", null, refresh));
        MaterialButton ppOff = ui.secondary("Desligar PayPal", 0);
        ppOff.setOnClickListener(v -> paySet("CHAOS_PAY_PAYPAL_PROVIDER", "PayPal", "off", null, refresh));
        b.addView(ui.evenRow(ppOn, ppOff), ui.gap(4));
        MaterialButton sandbox = ui.secondary("Sandbox (teste)", 0);
        sandbox.setOnClickListener(v -> paySet("CHAOS_PAYPAL_ENV", "PayPal sandbox", "sandbox", null, refresh));
        MaterialButton live = ui.danger("Live (real)", 0);
        live.setOnClickListener(v -> a.confirm("PayPal em Live?", "Doações passam a cobrar dinheiro de verdade. O Client ID, "
                + "o Secret e o Webhook ID salvos precisam ser os do app Live (os do Sandbox não funcionam em Live).",
                "Live", true, () -> paySet("CHAOS_PAYPAL_ENV", "PayPal live", "live", null, refresh)));
        b.addView(ui.evenRow(sandbox, live), ui.gap(4));
        MaterialButton donation = ui.secondary("Doação (DONATION)", 0);
        donation.setOnClickListener(v -> paySet("CHAOS_PAYPAL_CATEGORY", "Categoria", "DONATION", null, refresh));
        MaterialButton digital = ui.secondary("Bens digitais (DIGITAL_GOODS)", 0);
        digital.setOnClickListener(v -> paySet("CHAOS_PAYPAL_CATEGORY", "Categoria", "DIGITAL_GOODS", null, refresh));
        b.addView(ui.evenRow(donation, digital), ui.gap(4));
        TextView digitalHint = ui.hint("DIGITAL_GOODS só se o PayPal recusar a categoria de doação na sua conta.");
        b.addView(digitalHint, ui.gap(2));
        setup.add((View) sandbox.getParent());
        setup.add((View) donation.getParent());
        setup.add(digitalHint);
        // the webhook URLs to paste in the panels, from pay-status
        String[][] psp = {{"mercadopago", "Webhook do Mercado Pago (evento Pagamentos)"}, {"paypal", "Webhook do PayPal"}};
        for (int i = 0; i < psp.length; i++) {
            final String label = psp[i][1];
            TextView hookLabel = ui.hint(label + ":");
            b.addView(hookLabel, ui.gap(12));
            hooks[i] = ui.text("Toque em Estado para ver o endereço");
            hooks[i].setTextIsSelectable(true);
            b.addView(hooks[i]);
            setup.add(hookLabel);
            setup.add(hooks[i]);
            final TextView hv = hooks[i];
            MaterialButton copy = ui.flat("Copiar", R.drawable.ic_copy);
            copy.setOnClickListener(v -> {
                String url = hv.getText().toString();
                if (!url.startsWith("http")) {
                    a.snack("Toque em Estado primeiro (e salve o endereço do site se faltar).", false);
                    return;
                }
                a.copy(url, label + ": copiado.");
            });
            b.addView(copy, ui.gap(2));
            setup.add(copy);
        }
        MaterialButton on = ui.primary("Ativar worker", 0);
        on.setOnClickListener(v -> payCtl("Pagamentos: worker ativado", "pay-enable", 90, refresh));
        MaterialButton off = ui.danger("Desativar", 0);
        off.setOnClickListener(v -> a.confirm("Desativar o worker de doações?", "Doações novas ficam esperando a cobrança "
                + "até você ativar de novo. As chaves salvas ficam.", "Desativar", true,
                () -> payCtl("Pagamentos: worker desativado", "pay-disable", 60, refresh)));
        b.addView(ui.evenRow(on, off), ui.gap(12));
        MaterialButton test = ui.secondary("Testar", 0);
        test.setOnClickListener(v -> payCtl("Pagamentos: teste", "pay-test", 120, refresh));
        MaterialButton status = ui.secondary("Estado", R.drawable.ic_refresh);
        status.setOnClickListener(v -> payStatus(now, fields, hooks, true));
        b.addView(ui.evenRow(test, status), ui.gap(4));
        b.addView(ui.help("Testar só lê: confere as chaves no Mercado Pago e no PayPal e se a página de webhook responde "
                + "(401 = certo). Não cria cobrança."), ui.gap(2));
        buildRefund(b);
        setup.add(off);
        add(c, R.drawable.ic_key).mirror(now).more(setup.toArray(new View[0]));
    }

    // Refunds in one tap (O918, chaos-ctl.sh pay-find / pay-refund; docs/PAYMENTS.md "Reembolso em um toque"): find the
    // donation, then refund it through the provider's API after a dialog that shows the order line. The search word goes
    // on stdin; the order number and the cents are checked here (PayInfo) before anything is sent.
    private void buildRefund(LinearLayout b) {
        b.addView(ui.hint("Reembolso (O918):"), ui.gap(16));
        b.addView(ui.help("Até 7 dias da doação: reembolse (direito de arrependimento, CDC art. 49). Depois: caso a caso. "
                + "Chargeback: o jogo já tira as moedas sozinho. O jogo tira as moedas que sobraram em segundos; se o "
                + "jogador já gastou, a conta fica em 0, nunca negativa."), ui.gap(2));
        final TextView found = ui.text("");
        found.setTextIsSelectable(true);
        TextInputLayout query = ui.field("Buscar doação", "Número do pedido, da conta, nome do personagem ou id do pagamento", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        MaterialButton find = ui.secondary("Buscar doação", 0);
        find.setOnClickListener(v -> {
            String q = Ui.value(query).trim();
            if (!PayInfo.queryOk(q)) {
                query.setError("Letras, números, espaço, ponto, _ ou - (até 64).");
                return;
            }
            query.setError(null);
            if (!a.store.configured()) {
                a.snack("Configure o servidor na aba Config.", false);
                return;
            }
            result.running("Pagamentos: buscar doação");
            a.ctlAction("pay-find", 60, q + "\n", f -> {
                result.show("Pagamentos: buscar doação", f);
                found.setText(f.ok ? PayInfo.findSummary(f.raw) : f.title);
            });
        });
        b.addView(query, ui.gap(8));
        b.addView(find, ui.gap(2));
        b.addView(found, ui.gap(4));
        TextInputLayout order = ui.field("Pedido a reembolsar", "O número # da busca", "", InputType.TYPE_CLASS_NUMBER);
        TextInputLayout value = ui.field("Valor (R$ ou US$, vazio: tudo o que falta)", "Ex.: 9,90. Vazio devolve o resto.", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        MaterialButton refund = ui.danger("Reembolsar", 0);
        refund.setOnClickListener(v -> {
            String id = Ui.value(order).trim();
            String val = Ui.value(value).trim();
            order.setError(PayInfo.orderOk(id) ? null : "Só o número do pedido.");
            value.setError(PayInfo.cents(val) >= 0 ? null : "Um valor como 9,90, ou vazio.");
            if (PayInfo.refundArgs(id, val, 0) == null) {
                return;
            }
            if (!a.store.configured()) {
                a.snack("Configure o servidor na aba Config.", false);
                return;
            }
            // the order line for the dialog: pay-find with the order number, then ask
            a.ctlAction("pay-find", 60, id + "\n", f -> {
                java.util.Map<String, String> m = f.ok ? PayInfo.order(f.raw, id) : null;
                if (m == null) {
                    a.snack("Pedido #" + id + " não encontrado. Use Buscar doação.", false);
                    return;
                }
                // a part is sent with what the dialog shows as refunded: the server refuses it when that moved meanwhile
                final String args = PayInfo.refundArgs(id, val, PayInfo.refunded(m));
                if (args == null) {
                    a.snack("A busca não disse quanto já foi devolvido. Atualize o site e tente de novo.", false);
                    return;
                }
                long c = PayInfo.cents(val);
                String how = c > 0 ? PayInfo.money(c, m.getOrDefault("currency", "")) : "tudo o que falta";
                a.confirm("Reembolsar " + how + "?", PayInfo.refundAgain(m) + PayInfo.orderLine(m) + "\n\nO dinheiro volta ao pagador pelo "
                        + ("paypal".equals(m.get("provider")) ? "PayPal" : "Mercado Pago") + ". Não dá para desfazer.",
                        "Reembolsar", true, () -> {
                            result.running("Pagamentos: reembolso #" + id);
                            a.ctlAction(args, 120, r -> {
                                result.show("Pagamentos: reembolso #" + id, r);
                                String s = PayInfo.refundSummary(r.raw);
                                found.setText(s);
                                a.snack(s, r.ok);
                                if (r.ok) {
                                    Ui.setValue(value, "");
                                }
                            });
                        });
            });
        });
        b.addView(order, ui.gap(8));
        b.addView(value, ui.gap(4));
        b.addView(refund, ui.gap(4));
    }

    private void paySet(String key, String label, String value, TextInputLayout field, Runnable refresh) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running("Pagamentos: " + label);
        // the value is the command's stdin: never on its command line
        a.ctlAction("pay-set " + key, 40, value + "\n", f -> {
            result.show("Pagamentos: " + label, f);
            a.snack(label + ": " + (f.ok ? (value.isEmpty() ? "apagado" : "salvo") : f.title), f.ok);
            if (f.ok) {
                if (field != null) {
                    Ui.setValue(field, "");
                }
                refresh.run();
            }
        });
    }

    private void payCtl(String what, String args, int timeout, Runnable refresh) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, timeout, f -> {
            result.show(what, f);
            a.snack(what + ": " + (f.ok ? "feito" : f.title), f.ok);
            refresh.run();
        });
    }

    /** pay-status: the summary, each field saved or not, the two webhook URLs. */
    private void payStatus(TextView now, Map<String, TextInputLayout> fields, TextView[] hooks, boolean showResult) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        a.ctlAction("pay-status", 40, f -> {
            if (showResult || !f.ok) {
                result.show("Pagamentos", f);
            }
            if (!f.ok) {
                return;
            }
            now.setText(PayInfo.summary(f.raw));
            for (Map.Entry<String, TextInputLayout> e : fields.entrySet()) {
                e.getValue().setHelperText(PayInfo.fieldState(f.raw, e.getKey()));
            }
            String[] psp = {"mercadopago", "paypal"};
            for (int i = 0; i < psp.length; i++) {
                String url = PayInfo.webhook(f.raw, psp[i]);
                hooks[i].setText(url.isEmpty() ? "Sem endereço do site: salve o endereço do site acima." : url);
            }
        });
    }

    // login with Google or Discord (O903, chaos-ctl.sh oauth-status / oauth-set / oauth-test; server/README.md
    // "Login with Google or Discord (O903)")
    private void buildOAuth() {
        MaterialCardView c = ui.titledCard("Login com Google e Discord");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text(OAuthInfo.summary(""));
        b.addView(now);
        b.addView(ui.help("Os jogadores entram no jogo com a conta Google ou Discord. Ordem: toque em Estado, copie o "
                + "endereço de retorno abaixo e cole no Google Cloud e no Discord Developer Portal, cole aqui o Client ID e o "
                + "Client Secret de cada um, toque em Salvar e depois em Testar. O botão de cada provedor aparece no "
                + "launcher, no jogo e no site só quando as duas chaves estão salvas. As chaves vão pelo SSH, ficam só na "
                + "VPS (/etc/chaos/oauth.env, modo 640) e o app não as mostra de volta. Passo a passo: server/README.md "
                + "\"Login with Google or Discord (O903)\"."), ui.gap(4));
        final TextView redirect = ui.text("Toque em Estado para ver o endereço");
        final TextView origin = ui.text("");
        Runnable refresh = () -> oauthStatus(now, redirect, origin, false);
        final List<View> setup = new ArrayList<>();
        String[][] prov = {{"google", "Google", OAuthInfo.GOOGLE_ID, OAuthInfo.GOOGLE_SECRET},
            {"discord", "Discord", OAuthInfo.DISCORD_ID, OAuthInfo.DISCORD_SECRET}};
        for (String[] p : prov) {
            final String key = p[0];
            final String name = p[1];
            TextInputLayout id = ui.field(name + ": Client ID", "Cole o Client ID.", "",
                    InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            TextInputLayout sec = ui.field(name + ": Client Secret (senha)", "Cole o Client Secret.", "",
                    InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            final android.widget.EditText pe = sec.getEditText();
            if (pe != null) {
                // the window is FLAG_SECURE while the secret field is in focus or holds text
                final String skey = "oauth-" + key;
                pe.setOnFocusChangeListener((v, focus) -> a.secret(skey, focus || pe.length() > 0));
                pe.addTextChangedListener(new TextWatcher() {
                    @Override
                    public void beforeTextChanged(CharSequence s, int st, int cnt, int af) {
                    }

                    @Override
                    public void onTextChanged(CharSequence s, int st, int bf, int cnt) {
                    }

                    @Override
                    public void afterTextChanged(Editable ed) {
                        a.secret(skey, pe.hasFocus() || ed.length() > 0);
                    }
                });
            }
            MaterialButton save = ui.secondary("Salvar " + name, 0);
            save.setOnClickListener(v -> {
                String i = Ui.value(id).trim();
                String s = Ui.value(sec).trim();
                id.setError(null);
                sec.setError(null);
                if (i.isEmpty() || s.isEmpty()) {
                    (i.isEmpty() ? id : sec).setError("Cole o Client ID e o Client Secret juntos.");
                    return;
                }
                if (!OAuthInfo.valid(p[2], i)) {
                    id.setError(OAuthInfo.hint(p[2]));
                    return;
                }
                if (!OAuthInfo.valid(p[3], s)) {
                    sec.setError(OAuthInfo.hint(p[3]));
                    return;
                }
                oauthSet(key, name, OAuthInfo.payload(key, i, s), new TextInputLayout[] {id, sec}, refresh);
            });
            MaterialButton clear = ui.danger("Desligar " + name, 0);
            clear.setOnClickListener(v -> a.confirm("Desligar o login com " + name + "?", "As chaves salvas na VPS são "
                    + "apagadas e o botão some do launcher, do jogo e do site. Quem já ligou a conta continua entrando com a "
                    + "senha.", "Desligar", true, () -> oauthSet(key, name, "", null, refresh)));
            b.addView(id, ui.gap(8));
            b.addView(sec, ui.gap(4));
            b.addView(ui.evenRow(save, clear), ui.gap(2));
            setup.add(id);
            setup.add(sec);
            setup.add((View) save.getParent());
        }
        TextInputLayout site = ui.field("Endereço do site (vazio: o do site.env)", "https://seu-site.com", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        MaterialButton saveSite = ui.secondary("Salvar endereço", 0);
        saveSite.setOnClickListener(v -> {
            String value = Ui.value(site).trim();
            if (!OAuthInfo.validSite(value)) {
                site.setError(OAuthInfo.hint(OAuthInfo.SITE));
                return;
            }
            site.setError(null);
            oauthSet("site", "Endereço do site", value, new TextInputLayout[] {site}, refresh);
        });
        b.addView(site, ui.gap(8));
        b.addView(saveSite, ui.gap(2));
        setup.add(site);
        setup.add(saveSite);
        TextView redirectLabel = ui.hint("Endereço de retorno (Google: URIs de redirecionamento; Discord: OAuth2 > Redirects):");
        b.addView(redirectLabel, ui.gap(12));
        redirect.setTextIsSelectable(true);
        b.addView(redirect);
        MaterialButton copy = ui.flat("Copiar", R.drawable.ic_copy);
        copy.setOnClickListener(v -> {
            String url = redirect.getText().toString();
            if (!url.startsWith("https://")) {
                a.snack("Toque em Estado primeiro (e salve o endereço do site se faltar).", false);
                return;
            }
            a.copy(url, "Endereço de retorno: copiado.");
        });
        b.addView(copy, ui.gap(2));
        TextView originLabel = ui.hint("Google: origem JavaScript autorizada:");
        b.addView(originLabel, ui.gap(8));
        origin.setTextIsSelectable(true);
        b.addView(origin);
        setup.add(redirectLabel);
        setup.add(redirect);
        setup.add(copy);
        setup.add(originLabel);
        setup.add(origin);
        MaterialButton test = ui.secondary("Testar", 0);
        test.setOnClickListener(v -> {
            if (!a.store.configured()) {
                a.snack("Configure o servidor na aba Config.", false);
                return;
            }
            result.running("Login social: teste");
            a.ctlAction("oauth-test", 90, f -> {
                result.show("Login social: teste", f);
                a.snack(OAuthInfo.testSummary(f.raw), f.ok);
                refresh.run();
            });
        });
        MaterialButton status = ui.secondary("Estado", R.drawable.ic_refresh);
        status.setOnClickListener(v -> oauthStatus(now, redirect, origin, true));
        b.addView(ui.evenRow(test, status), ui.gap(12));
        b.addView(ui.help("Testar só lê: manda um código inventado ao Google e ao Discord (resposta invalid_grant = as chaves "
                + "estão certas) e confere se o site mostra os botões. Ninguém entra e nada é criado."), ui.gap(2));
        add(c, R.drawable.ic_key).mirror(now).more(setup.toArray(new View[0]));
    }

    private void oauthSet(String provider, String label, String value, TextInputLayout[] clear, Runnable refresh) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        if (value == null) {
            a.snack(label + ": valor recusado.", false);
            return;
        }
        result.running("Login social: " + label);
        // the id and the secret are the command's stdin: never on its command line
        a.ctlAction("oauth-set " + provider, 40, value + "\n", f -> {
            result.show("Login social: " + label, f);
            a.snack(label + ": " + (f.ok ? (value.isEmpty() ? "apagado" : "salvo") : f.title), f.ok);
            if (f.ok) {
                if (clear != null) {
                    for (TextInputLayout l : clear) {
                        Ui.setValue(l, "");
                    }
                }
                refresh.run();
            }
        });
    }

    /** oauth-status: the summary, the redirect address and the Google origin. */
    private void oauthStatus(TextView now, TextView redirect, TextView origin, boolean showResult) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        a.ctlAction("oauth-status", 40, f -> {
            if (showResult || !f.ok) {
                result.show("Login social", f);
            }
            if (!f.ok) {
                return;
            }
            now.setText(OAuthInfo.summary(f.raw));
            String url = OAuthInfo.redirect(f.raw);
            redirect.setText(url.isEmpty() ? "Sem endereço do site: salve o endereço do site acima." : url);
            origin.setText(OAuthInfo.origin(f.raw));
        });
    }

    // tester bots on the live server (chaos-ctl.sh testers, server/README.md "Tester bots")
    private void buildTesters() {
        MaterialCardView c = ui.titledCard("Testers");
        LinearLayout b = Ui.body(c);
        final Ui.Fold[] fold = new Ui.Fold[1]; // O798: Status writes the closed line (running, how many, online, counted)
        b.addView(ui.help("Personagens \"Tester\" jogam de verdade e anotam bugs. Precisam da chave do client em "
                + "/etc/chaos/tester-client-key. Param sozinhos no fim do tempo."));
        TextInputLayout count = ui.field("Quantos", "1 a 150.", "100", InputType.TYPE_CLASS_NUMBER);
        TextInputLayout minutes = ui.field("Minutos", "1 a 1440.", "60", InputType.TYPE_CLASS_NUMBER);
        b.addView(ui.evenRow(count, minutes), ui.gap(8));
        MaterialButton start = ui.primary("Iniciar", R.drawable.ic_play);
        start.setOnClickListener(v -> {
            int n = number(count, 1, 150), m = number(minutes, 1, 1440);
            if (n < 0 || m < 0) {
                return;
            }
            a.confirm("Iniciar " + n + " testers por " + m + " min?", "Se o ajudante de teste ainda não carregou, o "
                    + "servidor reinicia com 5 minutos de aviso e os testers entram 30 s depois.", "Iniciar", true,
                    () -> ctl("Iniciar testers", "testers start " + n + " " + m + " --checks --restart 300", 180, null));
        });
        MaterialButton stop = ui.danger("Parar", R.drawable.ic_stop);
        stop.setOnClickListener(v -> a.confirm("Parar os testers?", "Eles saem do jogo e o ajudante de teste é "
                + "removido.", "Parar", true, () -> ctl("Parar testers", "testers stop", 60, null)));
        b.addView(ui.evenRow(start, stop), ui.gap(8));
        // O249: the same run, but every tester first tests the passive tree keystones and masteries of its class
        MaterialButton tree = ui.secondary("Iniciar testando a árvore", R.drawable.ic_play);
        tree.setOnClickListener(v -> {
            int n = number(count, 1, 150), m = number(minutes, 1, 1440);
            if (n < 0 || m < 0) {
                return;
            }
            a.confirm("Iniciar " + n + " testers por " + m + " min, testando a árvore?", "Cada tester aloca os keystones "
                    + "e masteries da sua classe como um jogador, confere se o efeito aparece (totais da árvore, log de "
                    + "combate), diz \"não observável\" quando o cliente não vê, e zera a árvore. Vale 40 testers ou mais "
                    + "(uma classe por vez). O resultado por nó vai no Relatório. Se o ajudante de teste ainda não "
                    + "carregou, o servidor reinicia com 5 minutos de aviso.", "Iniciar", true,
                    () -> ctl("Iniciar testers (árvore)", "testers start " + n + " " + m + " --keystones --restart 300", 180, null));
        });
        b.addView(tree, ui.gap(8));
        // O110: the same run, but every tester first runs the system checks of its class (summons, party, rift, chests, Auto setup)
        MaterialButton checks = ui.secondary("Iniciar testando os sistemas", R.drawable.ic_play);
        checks.setOnClickListener(v -> {
            int n = number(count, 1, 150), m = number(minutes, 1, 1440);
            if (n < 0 || m < 0) {
                return;
            }
            a.confirm("Iniciar " + n + " testers por " + m + " min, testando os sistemas?", "Cada tester confere, uma vez, "
                    + "invocações e pets (lobo do Beastmaster, lacaios do Necromancer), grupo, rift, atlas de waystones, "
                    + "baú de recompensa, baú amaldiçoado e a lista do Auto setup da sua classe. Uma falha vira uma linha "
                    + "\"BUG ...\" no Relatório; o que não deu para testar aparece como \"skip\" com o motivo. Vale 20 "
                    + "testers ou mais, com pelo menos dois no jogo ao mesmo tempo. Se o ajudante de teste ainda não "
                    + "carregou, o servidor reinicia com 5 minutos de aviso.", "Iniciar", true,
                    () -> ctl("Iniciar testers (sistemas)", "testers start " + n + " " + m + " --checks --restart 300", 180, null));
        });
        b.addView(checks, ui.gap(8));
        MaterialButton status = ui.secondary("Status", R.drawable.ic_refresh);
        status.setOnClickListener(v -> a.ctlAction("testers status", 30, f -> {
            if (!f.ok) {
                result.show("Testers", f);
                return;
            }
            if (fold[0] != null) {
                fold[0].summary(FoldInfo.testersSummary(f.raw));
            }
            StringBuilder t = new StringBuilder();
            for (String line : f.raw.split("\n")) {
                int eq = line.indexOf('=');
                if (eq <= 0) {
                    continue;
                }
                String k = line.substring(0, eq), val = line.substring(eq + 1);
                switch (k) {
                    case "running": t.append("Rodando: ").append(val.equals("yes") ? "sim" : "não").append('\n'); break;
                    case "started": if (!val.isEmpty()) t.append("Início: ").append(val).append('\n'); break;
                    case "bots": t.append("Testers: ").append(val).append('\n'); break;
                    case "minutes": t.append("Minutos: ").append(val).append('\n'); break;
                    case "online": t.append("Online agora: ").append(val).append('\n'); break;
                    case "online_peak": t.append("Pico online: ").append(val).append('\n'); break;
                    case "online_server": if (!val.isEmpty()) t.append("Online no servidor: ").append(val).append('\n'); break;
                    case "logins": t.append("Logins: ").append(val).append('\n'); break;
                    case "deaths": t.append("Mortes: ").append(val).append('\n'); break;
                    case "helper_loaded": t.append("Ajudante carregado: ").append(val.equals("yes") ? "sim" : "não").append('\n'); break;
                    case "counted": t.append("Contam como jogadores: ").append(val.equals("on") ? "sim" : "não").append('\n'); break;
                    case "counted_left_min": t.append("Faltam: ").append(TestersCountedInfo.left(TestersCountedInfo.parse("counted=on\ncounted_left_min=" + val).leftMin)).append('\n'); break;
                    default: break;
                }
            }
            result.show("Testers", Friendly.ok("Feito", t.toString().trim(), f.raw));
        }));
        MaterialButton report = ui.secondary("Relatório", R.drawable.ic_search);
        report.setOnClickListener(v -> ctl("Relatório dos testers", "testers report", 120, null));
        b.addView(ui.evenRow(status, report), ui.gap(8));
        MaterialButton actions = ui.flat("Log das ações", R.drawable.ic_nav_logs);
        actions.setOnClickListener(v -> ctl("Log dos testers", "testers log 5000", 120, null));
        b.addView(actions, ui.gap(8));
        b.addView(ui.help("Cada rodada grava sozinha o log de tudo o que os testers fizeram e os erros que receberam, e "
                + "o relatório no fim. Ficam as 20 últimas rodadas na VPS. Log das ações traz até 5000 linhas: em Ver detalhes, "
                + "Compartilhar manda o log como arquivo .txt."), ui.gap(4));
        // closed test mode (O582): the bots play PvP, arena, battleground, guild, guild war, market, the bazaar lock and the raid only among
        // themselves, never with players (chaos-ctl.sh testers closed, server/README.md "Closed test mode")
        TextView closedNow = ui.text("Modo fechado (bots entre si): toque em Status");
        b.addView(closedNow, ui.gap(12));
        MaterialButton closedStatus = ui.secondary("Status", R.drawable.ic_refresh);
        closedStatus.setOnClickListener(v -> a.ctlAction("testers closed status", 30, f -> {
            if (!f.ok) {
                result.show("Modo fechado", f);
                return;
            }
            closedNow.setText("Modo fechado (bots entre si): "
                    + (f.raw.contains("closed=on") ? "ligado" : f.raw.contains("closed=off") ? "desligado" : "?"));
        }));
        MaterialButton closedOn = ui.secondary("Ligar", 0);
        closedOn.setOnClickListener(v -> a.confirm("Ligar o modo fechado?", "Os testers passam a jogar PvP, arena, "
                + "campo de batalha, guilda, guerra de guildas, mercado e o bloqueio do bazar, só entre si. Jogador "
                + "nunca é pareado, atacado, negociado nem vê ordem de tester.", "Ligar", false,
                () -> ctl("Modo fechado ligado", "testers closed on", 30, null)));
        MaterialButton closedOff = ui.secondary("Desligar", 0);
        closedOff.setOnClickListener(v -> ctl("Modo fechado desligado", "testers closed off", 30, null));
        b.addView(ui.evenRow(closedOn, closedOff), ui.gap(8));
        b.addView(closedStatus, ui.gap(8));
        // O797: testers count as players, a timed switch (chaos-ctl.sh testers counted, server/README.md "Tester bots"): while on, the bots
        // count as players online (status, site, this app); the record, the waiting list and the metrics never. It ends by itself
        TextView countedNow = ui.text("Contar como jogadores: toque em Status");
        b.addView(countedNow, ui.gap(12));
        b.addView(ui.help("Desligado por padrão. Ligado, os testers contam como jogadores online no app, no site e na lista do "
                + "servidor, para acompanhar a rodada. Nunca contam no recorde de jogadores, na fila de entrada, nas métricas nem "
                + "nos rankings. Desliga sozinho no fim do tempo."), ui.gap(4));
        MaterialButton countedStatus = ui.secondary("Status", R.drawable.ic_refresh);
        countedStatus.setOnClickListener(v -> a.ctlAction("testers counted status", 30, f -> {
            if (!f.ok) {
                result.show("Contar como jogadores", f);
                return;
            }
            countedNow.setText(TestersCountedInfo.parse(f.raw).summary());
        }));
        MaterialButton countedOn = ui.secondary("Ligar 4h", 0);
        countedOn.setOnClickListener(v -> a.confirm("Contar os testers como jogadores por 4 horas?", "Os testers aparecem como "
                + "jogadores online no app, no site e na lista do servidor. O recorde de jogadores, a fila de entrada, as métricas "
                + "e os rankings continuam sem eles. Desliga sozinho em 4 horas.", "Ligar", false,
                () -> a.ctlAction("testers counted on 4", 30, f -> {
                    if (!f.ok) {
                        result.show("Contar como jogadores", f);
                        return;
                    }
                    countedNow.setText(TestersCountedInfo.parse(f.raw).summary());
                })));
        MaterialButton countedOff = ui.secondary("Desligar", 0);
        countedOff.setOnClickListener(v -> a.ctlAction("testers counted off", 30, f -> {
            if (!f.ok) {
                result.show("Contar como jogadores", f);
                return;
            }
            countedNow.setText(TestersCountedInfo.parse(f.raw).summary());
        }));
        b.addView(ui.evenRow(countedOn, countedOff), ui.gap(8));
        b.addView(countedStatus, ui.gap(8));
        MaterialButton startCounted = ui.secondary("Iniciar contando como jogadores", 0);
        startCounted.setOnClickListener(v -> {
            int n = number(count, 1, 150), m = number(minutes, 1, 720);
            if (n < 0 || m < 0) {
                return;
            }
            a.confirm("Iniciar " + n + " testers por " + m + " min contando como jogadores?", "Os testers contam como jogadores "
                    + "online durante a rodada e mais 15 minutos; ao parar (sozinhos ou em Parar) deixam de contar. Até 720 minutos. "
                    + "O recorde, a fila, as métricas e os rankings nunca contam testers. Se o ajudante de teste ainda não "
                    + "carregou, o servidor reinicia com 5 minutos de aviso.", "Iniciar", true,
                    () -> ctl("Iniciar testers (contando como jogadores)", "testers start " + n + " " + m + " --counted --checks --restart 300", 180, null));
        });
        b.addView(startCounted, ui.gap(8));
        MaterialButton startClosed = ui.secondary("Iniciar em modo fechado", 0);
        startClosed.setOnClickListener(v -> {
            int n = number(count, 1, 150), m = number(minutes, 1, 1440);
            if (n < 0 || m < 0) {
                return;
            }
            a.confirm("Iniciar " + n + " testers por " + m + " min em modo fechado?", "Precisa do modo fechado ligado. Cria "
                    + "duas guildas de tester, e os bots testam arena, campo de batalha, Marches, guerra de guildas, mercado e "
                    + "o bloqueio do bazar entre si. No fim as guildas, as ordens e os registros da arena somem. Vale 6 testers "
                    + "ou mais.", "Iniciar", true,
                    () -> ctl("Iniciar testers (modo fechado)", "testers start " + n + " " + m + " --closed --restart 300", 180, null));
        });
        b.addView(startClosed, ui.gap(8));
        MaterialButton startJourney = ui.secondary("Iniciar jornada a pé (nível 8)", 0);
        startJourney.setOnClickListener(v -> {
            int n = number(count, 1, 150), m = number(minutes, 1, 1440);
            if (n < 0 || m < 0) {
                return;
            }
            a.confirm("Iniciar " + n + " testers por " + m + " min na jornada a pé?", "Precisa de testers novos "
                    + "(Apagar os testers antes). Eles começam no templo de Cinderhold no nível 8 e sobem de nível como um "
                    + "jogador: andam até o teleporte do templo, a escada da sala de teleportes e a caçada do nível, caçam, "
                    + "mudam de caçada quando o nível passa, voltam pelo Town Portal, vendem, compram poções e abrem o depot. "
                    + "O relatório mostra os minutos por nível contra o modelo.", "Iniciar", true,
                    () -> ctl("Iniciar testers (jornada a pé)", "testers start " + n + " " + m + " --journey --level 8 --restart 300", 180, null));
        });
        b.addView(startJourney, ui.gap(8));
        // O820: the guided run, a fixed command (4 bots, 90 minutes), the closed rows when Modo fechado > Ligar is on
        MaterialButton startGuided = ui.secondary("Iniciar rodada guiada (4 bots)", 0);
        startGuided.setOnClickListener(v -> a.confirm("Iniciar a rodada guiada com 4 bots por 90 min?", "Os 4 bots dividem "
                + "uma lista de todos os sistemas do jogo por área e fazem item por item: andam até lá, fazem, provam e "
                + "anotam OK, FALHA ou PULADO. Um item que falha tenta mais uma vez. Para os itens de modo fechado, ligue "
                + "antes Modo fechado > Ligar; sem ele ficam PULADO. O resultado sai em Relatório, seção \"Guided run "
                + "(O820)\". Se o ajudante de teste ainda não carregou, o servidor reinicia com 5 minutos de aviso.",
                "Iniciar", true,
                () -> ctl("Iniciar rodada guiada", "testers start 4 90 --guided --restart 300", 180, null)));
        b.addView(startGuided, ui.gap(8));
        MaterialButton clean = ui.flat("Apagar os testers", 0);
        clean.setOnClickListener(v -> a.confirm("Apagar todas as contas de tester?", "Apaga as contas, os "
                + "personagens e tudo deles. Se estão rodando, para agora e espera 2 minutos antes de apagar (um "
                + "toque só). O próximo Iniciar cria novos, com os níveis atuais.", "Apagar", true,
                () -> ctl("Apagar testers", "testers cleanup --yes", 240, null)));
        b.addView(clean, ui.gap(8));
        // O798: the closed mode, the rare starts and the wipe behind Mais
        fold[0] = add(c, R.drawable.ic_play).more(closedNow, (View) closedOn.getParent(), closedStatus, startClosed,
                startJourney, clean);
    }

    // journey bots on the live server (chaos-ctl.sh journey, server/README.md "Journey bots (O542)"): fresh Tester characters that play like players
    private void buildJourney() {
        MaterialCardView c = ui.titledCard("Bots de jornada");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("Personagens \"Tester\" novos (nível 1) jogam como jogadores: andam, caçam por nível, lutam, "
                + "pegam o loot, vendem e compram nos NPCs, exploram e abrem os sistemas do jogo. Sem teleporte, sem comando de GM. "
                + "Nunca entram na contagem de jogadores nem têm contato com jogadores. Não reinicia o servidor."));
        TextInputLayout count = ui.field("Quantos", "1 a 10.", "3", InputType.TYPE_CLASS_NUMBER);
        TextInputLayout minutes = ui.field("Minutos", "1 a 1440.", "180", InputType.TYPE_CLASS_NUMBER);
        b.addView(ui.evenRow(count, minutes), ui.gap(8));
        MaterialButton start = ui.primary("Iniciar", R.drawable.ic_play);
        start.setOnClickListener(v -> {
            int n = number(count, 1, 10), m = number(minutes, 1, 1440);
            if (n < 0 || m < 0) {
                return;
            }
            a.confirm("Iniciar " + n + " bots de jornada por " + m + " min?", "Cada bot é um Tester novo (Warrior, Ranger, "
                    + "Mystic em rodízio) que joga até o nível 25 ou até o tempo acabar.", "Iniciar", true,
                    () -> ctl("Iniciar bots de jornada", "journey start " + n + " " + m, 180, null));
        });
        MaterialButton stop = ui.danger("Parar", R.drawable.ic_stop);
        stop.setOnClickListener(v -> a.confirm("Parar os bots de jornada?", "Eles saem do jogo e gravam os números.", "Parar", true,
                () -> ctl("Parar bots de jornada", "journey stop", 60, null)));
        b.addView(ui.evenRow(start, stop), ui.gap(8));
        MaterialButton status = ui.secondary("Status", R.drawable.ic_refresh);
        status.setOnClickListener(v -> ctl("Bots de jornada", "journey status", 30, null));
        MaterialButton report = ui.secondary("Relatório", R.drawable.ic_search);
        report.setOnClickListener(v -> ctl("Relatório dos bots de jornada", "journey report", 120, null));
        b.addView(ui.evenRow(status, report), ui.gap(8));
        b.addView(ui.help("O relatório compara os minutos por nível com o modelo do servidor, lista mortes, lugares onde o bot "
                + "travou e o que ele tocou: sistemas, opcodes, cidades, áreas."), ui.gap(4));
        MaterialButton clean = ui.flat("Apagar os bots de jornada", 0);
        clean.setOnClickListener(v -> a.confirm("Apagar as contas dos bots de jornada?", "Apaga as contas, os personagens e tudo "
                + "deles. Se estão rodando, para agora e espera 2 minutos antes de apagar.", "Apagar", true,
                () -> ctl("Apagar bots de jornada", "journey cleanup --yes", 300, null)));
        b.addView(clean, ui.gap(8));
        add(c, R.drawable.ic_play).more(clean);
    }

    // the staff's live map of our test bots (chaos-ctl.sh botmap-build / botmap-status, O727, server/README.md "Bot live map (O727)"): the page is on the site
    // behind the staff login, the card builds its tiles and opens it in the browser. Our own bots only, never a player.
    private void buildBotMap() {
        MaterialCardView c = ui.titledCard("Mapa dos bots");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("Um mapa do mundo, com zoom, onde cada bot de teste (Testers e bots de jornada) aparece com nome, nível e o que está fazendo. "
                + "Tocando num bot: objetivo, o motivo, o lugar, a ação de agora, o plano e as últimas linhas do log. Só para a equipe: o mapa abre no site, "
                + "com o login de staff do site. Nunca mostra jogadores."));
        MaterialButton openMap = ui.primary("Abrir o mapa", R.drawable.ic_search);
        openMap.setOnClickListener(v -> a.ctlAction("botmap-status", 30, f -> {
            BotMapInfo info = f.ok ? BotMapInfo.parse(f.raw) : null;
            if (info == null) {
                result.show("Mapa dos bots", f);
                return;
            }
            if (info.page.isEmpty()) {
                result.show("Mapa dos bots", Friendly.ok("Sem endereço", info.summary(), f.raw));
                return;
            }
            try {
                a.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(info.page)));
            } catch (ActivityNotFoundException e) {
                result.show("Mapa dos bots", Friendly.ok("Sem navegador", "Abra este endereço no navegador: " + info.page, f.raw));
            }
        }));
        MaterialButton status = ui.secondary("Status", R.drawable.ic_refresh);
        status.setOnClickListener(v -> a.ctlAction("botmap-status", 30, f -> {
            BotMapInfo info = f.ok ? BotMapInfo.parse(f.raw) : null;
            result.show("Mapa dos bots", info == null ? f : Friendly.ok("Feito", info.summary(), f.raw));
        }));
        b.addView(ui.evenRow(openMap, status), ui.gap(8));
        MaterialButton build = ui.secondary("Montar o mapa", R.drawable.ic_play);
        build.setOnClickListener(v -> a.confirm("Montar o mapa dos bots?", "Desenha o mapa do mundo instalado, andar por andar, no site (alguns minutos; não "
                + "reinicia o servidor nem derruba ninguém). Refaça depois de mudar o mapa do jogo. Precisa de python3 com numpy e Pillow na VPS.",
                "Montar", false, () -> ctl("Montar o mapa dos bots", "botmap-build", 900, null)));
        MaterialButton rotate = ui.flat("Novo endereço do mapa", 0);
        rotate.setOnClickListener(v -> a.confirm("Montar de novo com um endereço novo?", "As imagens do mundo ficam numa pasta com um código secreto. "
                + "Isto monta o mapa de novo com outro código e apaga a pasta antiga.", "Montar", false,
                () -> ctl("Novo endereço do mapa", "botmap-build --rotate", 900, null)));
        b.addView(ui.evenRow(build, rotate), ui.gap(8));
        b.addView(ui.help("Os bots aparecem no mapa assim que entram (iniciar Testers ou Bots de jornada acima). Um bot sem notícia há 2 minutos fica cinza e "
                + "some depois de 10."), ui.gap(4));
        add(c, R.drawable.ic_search).more(rotate);
    }

    // bot detection: the highest scores of the last 24 hours (chaos-ctl.sh botcheck-top, O722; read only, never bans or kicks)
    private void buildBotCheck() {
        MaterialCardView c = ui.titledCard("Detecção de bots");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("As maiores notas das últimas 24 horas, uma linha por personagem, com os seis números da análise "
                + "(rota, regularidade, reação, cura, sessão e bônus de caminho). Nota acima de 70 vem marcada. Só leitura: "
                + "nada é banido nem desconectado, a decisão é da staff. No jogo, /botcheck Nome mostra os números de um personagem."));
        MaterialButton top20 = ui.secondary("Top 20", R.drawable.ic_search);
        top20.setOnClickListener(v -> ctl("Detecção de bots: top 20", "botcheck-top 20", 60, null));
        MaterialButton top50 = ui.secondary("Top 50", R.drawable.ic_search);
        top50.setOnClickListener(v -> ctl("Detecção de bots: top 50", "botcheck-top 50", 60, null));
        b.addView(ui.evenRow(top20, top50), ui.gap(8));
        add(c, R.drawable.ic_search);
    }

    // the machine: info, system updates, reboot (chaos-ctl.sh vps)
    private void buildVps() {
        MaterialCardView c = ui.titledCard("VPS");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("A máquina: memória, disco, atualizações do sistema e reinício. Para o resto, Logs > Terminal."));
        MaterialButton info = ui.secondary("Informações", R.drawable.ic_refresh);
        info.setOnClickListener(v -> a.ctlAction("vps info", 90, f -> {
            if (!f.ok) {
                result.show("VPS", f);
                return;
            }
            Map<String, String> m = new LinkedHashMap<>();
            for (String line : f.raw.split("\n")) {
                int eq = line.indexOf('=');
                if (eq > 0) {
                    m.put(line.substring(0, eq), line.substring(eq + 1));
                }
            }
            StringBuilder t = new StringBuilder();
            t.append("Máquina: ").append(m.getOrDefault("host", "?")).append('\n');
            t.append("Sistema: ").append(m.getOrDefault("os", "?")).append('\n');
            t.append("Ligada há: ").append(m.getOrDefault("uptime", "?")).append('\n');
            t.append("Carga: ").append(m.getOrDefault("load", "?")).append(" (").append(m.getOrDefault("cpus", "?"))
                    .append(" CPUs)\n");
            t.append("Memória: ").append(m.getOrDefault("mem_used_mb", "?")).append(" de ")
                    .append(m.getOrDefault("mem_total_mb", "?")).append(" MB\n");
            t.append("Disco: ").append(m.getOrDefault("disk_free_gb", "?")).append(" GB livres de ")
                    .append(m.getOrDefault("disk_total_gb", "?")).append(" GB\n");
            String up = m.getOrDefault("upgrades", "-1");
            t.append("Atualizações do sistema: ").append(up.equals("-1") ? "não sei" : up).append('\n');
            String php = m.getOrDefault("php", "");
            if (!php.isEmpty()) {
                t.append("PHP: ").append(php).append('\n');
            }
            String phpUp = m.getOrDefault("php_upgrades", "-1");
            if (!phpUp.equals("-1") && !phpUp.equals("0")) {
                t.append("Atualizações do PHP pendentes: ").append(phpUp).append(" (toque em Atualizar sistema)\n");
            }
            t.append("Precisa reiniciar: ").append("yes".equals(m.get("reboot_required")) ? "sim" : "não").append('\n');
            String at = m.getOrDefault("reboot_at", "");
            if (!at.isEmpty()) {
                t.append("Reinício marcado: ").append(at).append('\n');
            }
            result.show("VPS", Friendly.ok("Feito", t.toString().trim(), f.raw));
        }));
        MaterialButton upgrade = ui.secondary("Atualizar sistema", R.drawable.ic_backup);
        upgrade.setOnClickListener(v -> a.confirm("Atualizar o sistema da VPS?", "apt-get update e upgrade, em "
                + "segundo plano. O jogo continua rodando. Veja o andamento em Log da atualização.", "Atualizar", false,
                () -> ctl("Atualizar sistema", "vps upgrade", 30, null)));
        b.addView(ui.evenRow(info, upgrade), ui.gap(8));
        MaterialButton upLog = ui.flat("Log da atualização", R.drawable.ic_nav_logs);
        upLog.setOnClickListener(v -> ctl("Log da atualização", "vps upgrade-log 200", 30, null));
        b.addView(upLog, ui.gap(8));
        TextInputLayout minutes = ui.field("Reiniciar em (min)", "1 a 60.", "5", InputType.TYPE_CLASS_NUMBER);
        b.addView(minutes, ui.gap(8));
        MaterialButton reboot = ui.danger("Reiniciar VPS", R.drawable.ic_restart);
        reboot.setOnClickListener(v -> {
            int m = number(minutes, 1, 60);
            if (m < 0) {
                return;
            }
            a.confirm("Reiniciar a VPS em " + m + " min?", "Os jogadores são avisados e o jogo é salvo. A máquina "
                    + "inteira reinicia (jogo, site, banco). Pode cancelar até lá.", "Reiniciar", true,
                    () -> ctl("Reiniciar VPS", "vps reboot " + m, 30, null));
        });
        MaterialButton cancel = ui.secondary("Cancelar reinício", R.drawable.ic_stop);
        cancel.setOnClickListener(v -> ctl("Cancelar reinício", "vps reboot-cancel", 30, null));
        b.addView(ui.evenRow(reboot, cancel), ui.gap(8));
        add(c, R.drawable.ic_restart).more(minutes, (View) reboot.getParent());
    }

    // the chaos-* systemd units: list, start / stop / restart, log (chaos-ctl.sh services, service, service-log)
    private void buildServices() {
        MaterialCardView c = ui.titledCard("Serviços");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("Os serviços do jogo na VPS (servidor, backup, ajuda, Discord, pagamentos…). Toque em "
                + "Ver serviços e escolha um para ligar, desligar, reiniciar ou ver o log."));
        MaterialButton list = ui.secondary("Ver serviços", R.drawable.ic_search);
        list.setOnClickListener(v -> a.ctlAction("services", 30, f -> {
            if (!f.ok) {
                result.show("Serviços", f);
                return;
            }
            List<String> names = new ArrayList<>();
            List<CharSequence> labels = new ArrayList<>();
            for (String line : f.raw.split("\n")) {
                String[] p = line.trim().split("\\s+");
                if (p.length < 3 || !p[0].startsWith("chaos-")) {
                    continue;
                }
                names.add(p[0]);
                String state = p[1].equals("active") ? "ligado" : p[1].equals("inactive") ? "desligado"
                        : p[1].equals("failed") ? "falhou" : p[1];
                String item = p[0].replace(".service", "") + "  ·  " + state;
                if (p[1].equals("failed")) {
                    SpannableString red = new SpannableString(item);
                    red.setSpan(new ForegroundColorSpan(ui.error), item.length() - state.length(), item.length(),
                            Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
                    labels.add(red);
                } else {
                    labels.add(item);
                }
            }
            if (names.isEmpty()) {
                result.show("Serviços", Friendly.ok("Feito", "Nenhum serviço chaos-* nesta VPS.", f.raw));
                return;
            }
            new MaterialAlertDialogBuilder(a).setTitle("Serviços")
                    .setItems(labels.toArray(new CharSequence[0]), (d, w) -> serviceActions(names.get(w))).show();
        }));
        b.addView(list, ui.gap(8));
        add(c, 0);
    }

    private void serviceActions(String unit) {
        String q = Ssh.sq(unit);
        String[] acts = {"Ver log", "Reiniciar", "Ligar", "Desligar"};
        new MaterialAlertDialogBuilder(a).setTitle(unit).setItems(acts, (d, w) -> {
            switch (w) {
                case 0: ctl("Log de " + unit, "service-log " + q + " 200", 30, null); break;
                case 1: a.confirm("Reiniciar " + unit + "?", "O serviço para e liga de novo.", "Reiniciar", true,
                        () -> ctl("Reiniciar " + unit, "service " + q + " restart", 240, null)); break;
                case 2: ctl("Ligar " + unit, "service " + q + " start", 120, null); break;
                default: a.confirm("Desligar " + unit + "?", "Ele fica parado até você ligar de novo (ou até a "
                        + "VPS reiniciar).", "Desligar", true,
                        () -> ctl("Desligar " + unit, "service " + q + " stop", 240, null)); break;
            }
        }).show();
    }

    // a whole number in [lo, hi] from the field, or -1 with the field's error set
    private static int number(TextInputLayout l, int lo, int hi) {
        int n;
        try {
            n = Integer.parseInt(Ui.value(l).trim());
        } catch (NumberFormatException e) {
            n = -1;
        }
        if (n < lo || n > hi) {
            l.setError(lo + " a " + hi + ".");
            return -1;
        }
        l.setError(null);
        return n;
    }

    // health, disk cleanup and backups
    private void buildHealth() {
        MaterialCardView c = ui.titledCard("Saúde e espaço");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("Servidor, banco, site (nginx / PHP), disco e as sobras de atualizações em /var/tmp e "
                + "tfs.antes-* antigos."));
        MaterialButton health = ui.secondary("Verificar", R.drawable.ic_refresh);
        health.setOnClickListener(v -> a.ctlAction("health", 40, f -> {
            if (!f.ok) {
                result.show("Saúde", f);
                return;
            }
            StringBuilder s = new StringBuilder();
            for (String line : f.raw.split("\n")) {
                int eq = line.indexOf('=');
                if (eq <= 0) {
                    continue;
                }
                String k = line.substring(0, eq), val = line.substring(eq + 1);
                switch (k) {
                    case "service": s.append("Servidor: ").append(Friendly.state(val)).append('\n'); break;
                    case "database": s.append("Banco: ").append(val.equals("ok") ? "respondendo" : "fora do ar").append('\n'); break;
                    case "web": s.append("Site: ").append(val.equals("none") ? "nenhum serviço web achado" : val).append('\n'); break;
                    case "disk": s.append("Disco: ").append(val).append('\n'); break;
                    case "disk_free": s.append("Livre em /var/tmp: ").append(val).append('\n'); break;
                    case "mem": s.append("Memória: ").append(val).append('\n'); break;
                    case "cleanup": s.append("Para limpar: ").append(val.replace("item(s)", "itens")).append('\n'); break;
                    default: break;
                }
            }
            result.show("Saúde", Friendly.ok("Feito", s.toString().trim(), f.raw));
        }));
        MaterialButton clean = ui.danger("Limpar sobras", 0);
        clean.setOnClickListener(v -> a.ctlAction("cleanup", 40, f -> {
            if (!f.ok) {
                result.show("Limpar", f);
                return;
            }
            if (f.raw.contains("nothing to clean up")) {
                a.snack("Nada para limpar.", true);
                return;
            }
            a.confirm("Apagar estes arquivos?", f.raw.replace("would remove ", "").replace("(cleanup --yes removes them)", ""),
                    "Apagar", true, () -> ctl("Limpar sobras", "cleanup --yes", 120, null));
        }));
        b.addView(ui.evenRow(health, clean), ui.gap(8));
        MaterialButton backups = ui.secondary("Ver backups", R.drawable.ic_backup);
        backups.setOnClickListener(v -> a.ctlAction("backups", 30, f -> {
            if (!f.ok) {
                result.show("Backups", f);
                return;
            }
            StringBuilder s = new StringBuilder();
            for (String line : f.raw.split("\n")) {
                String[] p = line.split("\t");
                if (line.startsWith("dir=")) {
                    s.append("Pasta: ").append(line.substring(4)).append("\n\n");
                } else if (p.length == 4) {
                    long bytes;
                    try {
                        bytes = Long.parseLong(p[2].trim());
                    } catch (NumberFormatException e) {
                        bytes = 0;
                    }
                    String size = bytes >= 1048576 ? (bytes / 1048576) + " MB" : (bytes / 1024) + " KB";
                    s.append(p[0].equals("db") ? "Banco  " : "Arquivos  ").append(p[1]).append("  ").append(size)
                            .append('\n');
                }
            }
            result.show("Backups", Friendly.ok("Feito", s.toString().trim()
                    + "\n\nRestaurar é pela VPS (docs/LAUNCH.md, Incident runbook): o app não restaura banco.", f.raw));
        }));
        b.addView(backups, ui.gap(4));
        // the clock zone (chaos-ctl.sh timezone [set], O439): the game reads the VPS's local time
        b.addView(ui.help("Fuso horário: o Founder Pack, a Season 1, o bônus de lançamento dos criadores e o salvamento "
                + "das 06:00 usam a hora da VPS, que precisa ser a de São Paulo (UTC-3). Ajustar não reinicia o jogo."),
                ui.gap(12));
        MaterialButton tz = ui.secondary("Ver fuso horário", R.drawable.ic_refresh);
        tz.setOnClickListener(v -> timezone("Fuso horário", "timezone", false));
        MaterialButton tzSet = ui.danger("Ajustar para São Paulo", 0);
        tzSet.setOnClickListener(v -> a.confirm("Ajustar o fuso da VPS para São Paulo?", "A VPS passa a usar America/Sao_Paulo "
                + "(UTC-3). O jogo que já está rodando só pega o fuso novo quando reiniciar (Painel > Servidor): o app não "
                + "reinicia nada sozinho.", "Ajustar", true, () -> timezone("Ajustar fuso", "timezone set", true)));
        b.addView(ui.evenRow(tz, tzSet), ui.gap(4));
        add(c, 0).more(clean, tzSet);
    }

    // the failsafe of the watchdog (chaos-ctl.sh failsafe-status | failsafe-set autoRollback on|off | failsafe-install, O830;
    // server/README.md "Failsafe (O830)"): the game comes back by itself; the owner sees what it did and switches the
    // automatic rollback
    private void buildFailsafe() {
        MaterialCardView c = ui.titledCard("Failsafe (volta sozinho)");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("A cada minuto o vigia da VPS confere e conserta sozinho: reinicia o banco de dados quando cai "
                + "(e o jogo depois que o banco responde), os serviços ao lado do jogo (tela de login, ponte e túnel), "
                + "liga depois de um reinício da VPS o que estava ligado e compacta os logs quando o disco enche. Se o jogo "
                + "cair 5 vezes em 15 minutos logo depois de uma atualização, avisa no Discord; com a volta automática "
                + "ligada, volta à versão anterior uma vez (o banco não é mexido). A VPS desligada não volta daqui: veja "
                + "docs/LAUNCH.md, Running it."));
        MaterialButton status = ui.primary("Estado", R.drawable.ic_refresh);
        status.setOnClickListener(v -> ctl("Failsafe", "failsafe-status", 60, null));
        MaterialButton install = ui.secondary("Instalar ou atualizar", 0);
        install.setOnClickListener(v -> a.confirm("Instalar o failsafe?", "Copia o vigia e o reinício automático do banco "
                + "(só o que mudou) e liga o timer. Não reinicia o jogo nem o banco.", "Instalar", false,
                () -> ctl("Instalar failsafe", "failsafe-install", 120, null)));
        b.addView(ui.evenRow(status, install), ui.gap(8));
        MaterialButton rbOn = ui.danger("Ligar volta automática", 0);
        rbOn.setOnClickListener(v -> a.confirm("Ligar a volta automática?", "Se o jogo cair 5 vezes em 15 minutos até 2 "
                + "horas depois de uma atualização, o vigia volta à versão anterior sozinho, uma vez. O banco não é mexido.",
                "Ligar", true, () -> ctl("Volta automática", "failsafe-set autoRollback on", 30, null)));
        MaterialButton rbOff = ui.secondary("Desligar volta automática", 0);
        rbOff.setOnClickListener(v -> ctl("Volta automática", "failsafe-set autoRollback off", 30, null));
        b.addView(ui.evenRow(rbOn, rbOff), ui.gap(4));
        add(c, R.drawable.ic_refresh).more(install, rbOn);
    }

    // O982: the 16-bit spell ids switch of config.lua (chaos-ctl.sh widespellids-status / -on / -off; server/README.md
    // "Wide spell ids"). The new spells of every class (ids 256-444) are cast only with it on.
    private void buildWideSpellIds() {
        MaterialCardView c = ui.titledCard("Ids largos de magia");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("As magias novas de cada classe usam ids de 256 a 444. O jogo só aceita esses ids com esta chave "
                + "ligada (config.lua chaosWideSpellIds). Ligue só quando o motor com o patch 0079 e o cliente que pede os "
                + "ids largos estiverem no ar. Um cliente antigo segue jogando, só não vê as magias novas. Vale no próximo "
                + "reinício, ou na hora com Ligar e reiniciar."));
        MaterialButton status = ui.primary("Estado", R.drawable.ic_refresh);
        status.setOnClickListener(v -> ctl("Ids largos de magia", "widespellids-status", 30, null));
        MaterialButton on = ui.secondary("Ligar", 0);
        on.setOnClickListener(v -> a.confirm("Ligar os ids largos de magia?", "Grava chaosWideSpellIds = true no config.lua. "
                + "Vale no próximo reinício do jogo.", "Ligar", false,
                () -> ctl("Ligar ids largos", "widespellids-on", 30, null)));
        b.addView(ui.evenRow(status, on), ui.gap(8));
        MaterialButton onNow = ui.danger("Ligar e reiniciar", R.drawable.ic_restart);
        onNow.setOnClickListener(v -> a.confirm("Ligar e reiniciar agora?", "Grava chaosWideSpellIds = true e reinicia o "
                + "jogo na hora. Os jogadores são desconectados.", "Ligar e reiniciar", true,
                () -> ctl("Ligar ids largos", "widespellids-on restart", 90, null)));
        MaterialButton off = ui.secondary("Desligar", 0);
        off.setOnClickListener(v -> a.confirm("Desligar os ids largos de magia?", "Grava chaosWideSpellIds = false. As magias "
                + "novas deixam de ser aceitas no próximo reinício.", "Desligar", true,
                () -> ctl("Desligar ids largos", "widespellids-off", 30, null)));
        b.addView(ui.evenRow(onNow, off), ui.gap(4));
        add(c, R.drawable.ic_refresh).more(onNow, off);
    }

    // the clock zone of the VPS: the command exits 1 when the zone is wrong, so its lines are read whatever the exit code
    private void timezone(String what, String args, boolean set) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, 60, f -> {
            TimezoneInfo t = TimezoneInfo.parse(f.raw);
            Friendly shown = f;
            if (t != null) {
                String text = set ? t.afterSet() : t.summary();
                shown = t.ok ? Friendly.ok(set ? "Fuso ajustado" : "Fuso certo", text, f.raw)
                        : Friendly.fail(set ? "Fuso ainda errado" : "Fuso errado", text, f.raw);
            }
            result.show(what, shown);
            a.snack(what + ": " + (shown.ok ? "feito" : shown.title), shown.ok);
        });
    }

    // the launch list against the installed server (chaos-ctl.sh launch-check, O440; read only)
    private void buildLaunchCheck() {
        add(new LaunchCheckCard(a).card, 0);
    }

    // the game server as the system user chaos instead of root (chaos-ctl.sh server-user status | fix; server/README.md
    // "Server user")
    private void buildServerUser() {
        MaterialCardView c = ui.titledCard("Servidor como usuário chaos");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text(ServerUserInfo.summary(""));
        b.addView(now);
        b.addView(ui.help("O motor avisa no log \"executed as root user\" quando o jogo roda como root. Corrigir cria o "
                + "usuário chaos, passa a ele só as pastas que o jogo grava (saves, banco do kit, logs), instala a unidade "
                + "com User=chaos (a antiga fica guardada) e confere. O repositório continua do root. O servidor só passa a "
                + "rodar como chaos depois de reiniciar a unidade."), ui.gap(4));
        MaterialButton see = ui.secondary("Ver", R.drawable.ic_refresh);
        see.setOnClickListener(v -> serverUserStatus(now, true));
        MaterialButton log = ui.secondary("Log do reinício", R.drawable.ic_nav_logs);
        log.setOnClickListener(v -> ctl("Log do reinício", "server-user log 60", 30, null));
        b.addView(ui.evenRow(see, log), ui.gap(8));
        MaterialButton fix = ui.primary("Corrigir", 0);
        fix.setOnClickListener(v -> a.confirm("Passar o servidor para o usuário chaos?", "Cria o usuário chaos (se faltar), "
                + "passa a ele as pastas que o jogo grava e instala a unidade com User=chaos. A unidade antiga fica "
                + "guardada em /var/lib/chaos/server-user e volta sozinha se algo falhar. O servidor NÃO reinicia agora: "
                + "ele segue como root até você reiniciar (Corrigir e reiniciar, ou Painel > Reiniciar em…).",
                "Corrigir", false, () -> serverUserFix("server-user fix", now)));
        MaterialButton fixRestart = ui.danger("Corrigir e reiniciar (5 min)", R.drawable.ic_restart);
        fixRestart.setOnClickListener(v -> a.confirm("Corrigir e reiniciar em 5 minutos?", "Faz o Corrigir e avisa os "
                + "jogadores. Em 5 minutos o servidor para (salva), passa as pastas de novo, liga como chaos e confere. "
                + "Os jogadores são desconectados. Se não subir como chaos, a unidade antiga volta e liga sozinha. "
                + "Acompanhe com Log do reinício e Ver.", "Corrigir e reiniciar", true,
                () -> serverUserFix("server-user fix --restart 300", now)));
        b.addView(ui.evenRow(fix, fixRestart), ui.gap(4));
        // O765: chaos-ctl.sh server-user rollback (the newest kept unit back, daemon-reload, no restart)
        MaterialButton undo = ui.flat("Desfazer (unidade antiga)", 0);
        undo.setOnClickListener(v -> a.confirm("Voltar a unidade antiga?", "Põe de volta a unidade guardada pelo último "
                + "Corrigir (o jogo volta a rodar como antes, root) e recarrega o systemd. Não reinicia: vale no próximo "
                + "reinício.", "Desfazer", true, () -> ctl("Desfazer servidor como chaos", "server-user rollback", 60, null)));
        b.addView(undo, ui.gap(4));
        add(c, 0).mirror(now).more(fixRestart, undo);
    }

    /** server-user status: the summary of the card. */
    private void serverUserStatus(TextView now, boolean showResult) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        a.ctlAction("server-user status", 40, f -> {
            if (!f.ok) {
                result.show("Servidor como chaos", f);
                return;
            }
            now.setText(ServerUserInfo.summary(f.raw));
            if (showResult) {
                result.show("Servidor como chaos", Friendly.ok("Feito", ServerUserInfo.summary(f.raw), f.raw));
            }
        });
    }

    private void serverUserFix(String args, TextView now) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running("Servidor como chaos");
        a.ctlAction(args, 240, f -> {
            result.show("Servidor como chaos", f.ok ? Friendly.ok("Feito", ServerUserInfo.fixSummary(f.raw), f.raw) : f);
            a.snack("Servidor como chaos: " + (f.ok ? "feito" : f.title), f.ok);
            if (f.ok) {
                serverUserStatus(now, false);
            }
        });
    }

    // O1138: the site's two client packages on Cloudflare R2 (chaos-ctl.sh r2-set / r2-status / r2-push / r2-off); the key
    // goes on stdin, never on the command line
    private void buildR2() {
        MaterialCardView c = ui.titledCard("Downloads no R2");
        LinearLayout b = Ui.body(c);
        TextView now = ui.text("Toque em Ver para ler o estado");
        b.addView(now);
        b.addView(ui.help("Os pacotes do jogo para Windows e Linux saem do R2, o armazenamento da Cloudflare, e não da VPS. "
                + "Preencha os campos, toque em Salvar e depois em Enviar pacotes. O site só troca o link depois de conferir "
                + "o arquivo no endereço novo. A partir daí, cada atualização envia a versão nova sozinha. Enviar o jogo "
                + "faz o mesmo com os arquivos do launcher e das atualizações. Os arquivos da VPS continuam lá: Desligar e "
                + "Jogo pela VPS voltam para eles. Passo a passo: docs/SEGURANCA.md, seção 5.2."), ui.gap(4));
        int plain = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
        TextInputLayout account = ui.field("ID da conta (Account ID)", "32 letras e números.", "", plain);
        TextInputLayout bucket = ui.field("Nome do bucket", "Ex.: chaos-downloads", "", plain);
        TextInputLayout address = ui.field("Endereço dos downloads", "Ex.: dl.seudominio.com", "",
                plain | InputType.TYPE_TEXT_VARIATION_URI);
        TextInputLayout id = ui.field("Access Key ID", "Vazio, junto com o segredo, mantém a chave salva.", "", plain);
        TextInputLayout secret = ui.field("Secret Access Key", "Só aparece uma vez na Cloudflare.", "",
                plain | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        final android.widget.EditText se = secret.getEditText();
        if (se != null) {
            // the window is FLAG_SECURE while the secret is in focus or holds text
            se.setOnFocusChangeListener((v, focus) -> a.secret("r2", focus || se.length() > 0));
        }
        MaterialButton save = ui.secondary("Salvar", 0);
        save.setOnClickListener(v -> {
            String ac = Ui.value(account).trim().toLowerCase(java.util.Locale.ROOT);
            String bu = Ui.value(bucket).trim();
            String ad = Ui.value(address).trim().toLowerCase(java.util.Locale.ROOT);
            String ki = Ui.value(id).trim();
            String ks = Ui.value(secret).trim();
            account.setError(ac.matches("[0-9a-f]{32}") ? null : "São 32 caracteres, de 0 a 9 e de a a f.");
            bucket.setError(bu.matches("[a-z0-9][a-z0-9-]{1,61}[a-z0-9]") ? null : "Letras minúsculas, números e hífen.");
            address.setError(validTunnelHost(ad) ? null : "Um endereço como dl.seudominio.com.");
            boolean keep = ki.isEmpty() && ks.isEmpty();
            id.setError(keep || ki.matches("[0-9a-fA-F]{32}") ? null : "São 32 caracteres.");
            secret.setError(keep || ks.matches("[0-9a-fA-F]{64}") ? null : "São 64 caracteres.");
            if (account.getError() != null || bucket.getError() != null || address.getError() != null
                    || id.getError() != null || secret.getError() != null) {
                return;
            }
            if (!a.store.configured()) {
                a.snack("Configure o servidor na aba Config.", false);
                return;
            }
            result.running("Downloads no R2");
            a.ctlAction("r2-set " + ac + " " + bu + " " + ad, 120, keep ? "\n" : ki + "\n" + ks + "\n", f -> {
                result.show("Downloads no R2", f);
                a.snack("Downloads no R2: " + (f.ok ? "salvo, a chave abre o bucket" : f.title), f.ok);
                if (f.ok) {
                    Ui.setValue(id, "");
                    Ui.setValue(secret, "");
                    a.secret("r2", false);
                }
            });
        });
        MaterialButton see = ui.secondary("Ver", R.drawable.ic_refresh);
        see.setOnClickListener(v -> r2("status", 60, now));
        MaterialButton push = ui.primary("Enviar pacotes", R.drawable.ic_send);
        push.setOnClickListener(v -> a.confirm("Enviar os pacotes para o R2?", "Envia cerca de 1 GB da VPS uma vez por "
                + "versão, o que pode levar alguns minutos. O site só troca o link se o arquivo abrir no endereço novo.",
                "Enviar", false, () -> r2("push", 3600, now)));
        MaterialButton off = ui.secondary("Desligar", 0);
        off.setOnClickListener(v -> a.confirm("Voltar aos arquivos da VPS?", "O site volta a oferecer os pacotes pela VPS. O "
                + "bucket não é apagado.", "Desligar", true, () -> r2("off", 60, now)));
        b.addView(account, ui.gap(8));
        b.addView(bucket, ui.gap(4));
        b.addView(address, ui.gap(4));
        b.addView(id, ui.gap(4));
        b.addView(secret, ui.gap(4));
        b.addView(ui.evenRow(save, see), ui.gap(4));
        MaterialButton gamePush = ui.primary("Enviar o jogo", R.drawable.ic_send);
        gamePush.setOnClickListener(v -> a.confirm("Enviar os arquivos do jogo para o R2?", "São os arquivos grandes que o "
                + "launcher e o atualizador baixam. A VPS envia tudo uma vez e depois só o que mudou. Os jogadores não "
                + "precisam de versão nova.", "Enviar", false, () -> r2("game-push", 3600, now)));
        MaterialButton gameOff = ui.secondary("Jogo pela VPS", 0);
        gameOff.setOnClickListener(v -> a.confirm("Voltar o jogo para a VPS?", "O site volta a entregar os arquivos do "
                + "launcher e das atualizações. O bucket não é apagado.", "Voltar", true, () -> r2("game-off", 60, now)));
        b.addView(ui.evenRow(push, off), ui.gap(4));
        b.addView(ui.evenRow(gamePush, gameOff), ui.gap(4));
        add(c, 0).mirror(now);
    }

    private void r2(String sub, int seconds, TextView now) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running("Downloads no R2");
        a.ctlAction("r2-" + sub, seconds, f -> {
            if (f.ok) {
                String was = sub.equals("status") ? "" : now.getText().toString();
                boolean pack = f.raw.contains("r2=on") || !f.raw.contains("r2=") && was.contains("Downloads: pelo R2");
                boolean game = f.raw.contains("game=on") || !f.raw.contains("game=") && was.contains("Jogo: pelo R2");
                now.setText("Downloads: " + (pack ? "pelo R2" : "pela VPS") + " · Jogo: " + (game ? "pelo R2" : "pela VPS")
                        + (f.raw.contains("access=") ? " · Chave: " + (f.raw.contains("access=ok") ? "ok" : "sem acesso") : ""));
            }
            result.show("Downloads no R2", f);
        });
    }

    // the site and the client update on their own
    private void buildSiteClient() {
        MaterialCardView c = ui.titledCard("Site e update do client");
        LinearLayout b = Ui.body(c);
        MaterialButton site = ui.secondary("Reinstalar o site", 0);
        site.setOnClickListener(v -> a.confirm("Reinstalar o site?", "Roda o website/install_site.sh (idempotente: "
                + "copia o overlay, refaz a config e as tabelas). O site fica no ar.", "Reinstalar", false,
                () -> ctl("Reinstalar o site", "site-install", 30, null)));
        MaterialButton siteLog = ui.flat("Log do site", R.drawable.ic_nav_logs);
        siteLog.setOnClickListener(v -> {
            a.showTab(MainActivity.TAB_LOGS, true);
            a.logs.openUpdate("site-log");
        });
        b.addView(ui.evenRow(site, siteLog));
        TextInputLayout tag = ui.field("Release do client", "Ex.: winpkg-47. Publica o update assinado que os clients "
                + "baixam ao abrir (precisa ser mais nova que a publicada).", "", 0);
        b.addView(tag, ui.gap(8));
        MaterialButton pub = ui.primary("Publicar update", R.drawable.ic_send);
        pub.setOnClickListener(v -> {
            String t = Ui.value(tag);
            if (!t.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,63}") || t.contains("..")) {
                tag.setError("Uma tag de release, ex.: winpkg-47.");
                return;
            }
            tag.setError(null);
            a.confirm("Publicar o update do client " + t + "?", "Os jogadores recebem os arquivos novos na próxima vez "
                    + "que abrirem o client.", "Publicar", false,
                    () -> ctl("Publicar " + t, "publish-update " + Ssh.sq(t), 30, null));
        });
        MaterialButton pubLog = ui.flat("Log da publicação", R.drawable.ic_nav_logs);
        pubLog.setOnClickListener(v -> {
            a.showTab(MainActivity.TAB_LOGS, true);
            a.logs.openUpdate("publish-log");
        });
        b.addView(ui.evenRow(pub, pubLog), ui.gap(8));
        TextInputLayout apkTag = ui.field("Release do app Android", "Ex.: android-31. O app do celular baixa e instala "
                + "o APK dessa release (do workflow Android client) quando abre. Não precisa de um update novo do client.",
                "", 0);
        b.addView(apkTag, ui.gap(8));
        MaterialButton apkPub = ui.primary("Publicar app Android", R.drawable.ic_send);
        apkPub.setOnClickListener(v -> {
            String t = Ui.value(apkTag);
            if (!t.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,63}") || t.contains("..")) {
                apkTag.setError("Uma tag de release, ex.: android-31.");
                return;
            }
            apkTag.setError(null);
            a.confirm("Publicar o app Android " + t + "?", "Os celulares oferecem a troca do app na próxima vez que "
                    + "abrirem o client.", "Publicar", false,
                    () -> ctl("Publicar app " + t, "publish-apk " + Ssh.sq(t), 30, null));
        });
        MaterialButton apkOff = ui.secondary("Tirar o app do update", 0);
        apkOff.setOnClickListener(v -> a.confirm("Tirar o app Android do update?", "Os celulares deixam de ver a "
                + "oferta de um app novo. O APK publicado é apagado do site.", "Tirar", true,
                () -> ctl("Tirar o app Android", "publish-apk --remove", 30, null)));
        b.addView(ui.evenRow(apkPub, apkOff), ui.gap(8));
        TextInputLayout unityTag = ui.field("Release do client Unity (beta)", "Ex.: unity-3. A release que tem o zip "
                + "CindersOfChaos-Unity-Windows.zip do workflow Unity prototype. O launcher passa a oferecer o client "
                + "Unity ao lado do principal. O update do client principal não muda.", "", 0);
        b.addView(unityTag, ui.gap(8));
        MaterialButton unityPub = ui.primary("Publicar client Unity", R.drawable.ic_send);
        unityPub.setOnClickListener(v -> {
            String t = Ui.value(unityTag);
            if (!t.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,63}") || t.contains("..")) {
                unityTag.setError("Uma tag de release, ex.: unity-3.");
                return;
            }
            unityTag.setError(null);
            a.confirm("Publicar o client Unity " + t + "?", "Quem escolher o client Unity (beta) no launcher recebe os "
                    + "arquivos na próxima vez que abrir. O client principal não muda.", "Publicar", false,
                    () -> ctl("Publicar Unity " + t, "publish-unity " + Ssh.sq(t), 30, null));
        });
        b.addView(unityPub, ui.gap(8));
        MaterialButton dl = ui.secondary("Trocar os downloads do site", 0);
        dl.setOnClickListener(v -> a.confirm("Trocar os downloads do site?", "Baixa o pacote Windows e o Linux da release "
                + "mais nova para a página de downloads. Não reinicia o servidor e não mexe no update do client. "
                + "Os arquivos de antes ficam como .prev.", "Trocar", false,
                () -> ctl("Trocar os downloads", "update-downloads", 30, null)));
        MaterialButton dlLog = ui.flat("Log da atualização", R.drawable.ic_nav_logs);
        dlLog.setOnClickListener(v -> {
            a.showTab(MainActivity.TAB_LOGS, true);
            a.logs.openUpdate("update-log");
        });
        b.addView(ui.evenRow(dl, dlLog), ui.gap(8));
        b.addView(ui.help("A versão publicada, a release mais nova e a release dos downloads aparecem em Painel > "
                + "Atualizar servidor > Verificar. Quem baixou o pacote do site e vê um update por cima dele precisa "
                + "deste botão: o pacote do site é o que ele baixa."), ui.gap(8));
        // O798: the rare ones behind Mais (the app out of the update, the Unity beta, the site downloads)
        add(c, R.drawable.ic_send).more(apkOff, unityTag, unityPub, (View) dl.getParent());
    }

    // the map inbox: areas asked for in chat, published for the map editor on the owner's PC (docs/MAP_GUIDE.md "Map inbox")
    private void buildMapInbox() {
        MaterialCardView c = ui.titledCard("Mapas pedidos");
        LinearLayout b = Ui.body(c);
        MaterialButton pub = ui.primary("Publicar áreas", R.drawable.ic_send);
        pub.setOnClickListener(v -> a.confirm("Publicar as áreas pedidas?", "Monta os arquivos do editor de mapas (as áreas "
                + "pendentes e aprovadas da pasta inbox do repositório na VPS) e mostra o endereço para o fetch-areas.bat "
                + "do Windows. Não reinicia nada e não mexe no mapa do jogo.", "Publicar", false,
                () -> ctl("Publicar áreas", "areas-publish", 120, null)));
        MaterialButton rot = ui.secondary("Novo endereço", 0);
        rot.setOnClickListener(v -> a.confirm("Trocar o endereço das áreas?", "Cria um endereço novo e apaga a pasta do "
                + "antigo. Depois disso o fetch-areas.bat precisa do endereço novo.", "Trocar", false,
                () -> ctl("Novo endereço das áreas", "areas-publish --rotate", 120, null)));
        b.addView(ui.evenRow(pub, rot));
        // O765: areas-publish --pictures (the previews too: numpy, Pillow and the sprite pair on the VPS)
        MaterialButton pics = ui.flat("Publicar com imagens", 0);
        pics.setOnClickListener(v -> a.confirm("Publicar as áreas com imagens?", "O mesmo que Publicar áreas, mais uma imagem "
                + "de cada área. Precisa de numpy, Pillow e dos sprites na VPS (Comandos > Assistir jogador > Baixar sprites). Leva mais "
                + "tempo.", "Publicar", false, () -> ctl("Publicar áreas com imagens", "areas-publish --pictures", 600, null)));
        b.addView(pics, ui.gap(4));
        b.addView(ui.help("Fluxo: peça a área no chat, o Claude gera e manda para o repositório; depois de unir na main e "
                + "atualizar o servidor (Painel > Atualizar servidor), toque em Publicar áreas, copie a linha url= "
                + "(toque em copiar no resultado) e rode fetch-areas.bat no Windows. O endereço é secreto: quem o tem "
                + "baixa as áreas, que não têm nada sigiloso."), ui.gap(8));
        add(c, 0).more(rot, pics);
    }

    // the house fixer of the world map (O742 / O758, chaos-ctl.sh house-fix): the dry run reads the map, the fix stops the
    // server, keeps a dated copy of the map, writes the planned tile flags (map_write_guard.py) and starts the server again
    private void buildHouseFix() {
        MaterialCardView c = ui.titledCard("Casas do mapa");
        LinearLayout b = Ui.body(c);
        MaterialButton dry = ui.secondary("Ver correções de casas", 0);
        dry.setOnClickListener(v -> houseFix("Ver correções de casas", HouseFixInfo.DRY_RUN, 600));
        MaterialButton fix = ui.primary("Corrigir casas", 0);
        fix.setOnClickListener(v -> a.confirm("Corrigir as casas do mapa?", "O servidor para (os jogadores caem, tudo é "
                + "salvo), o mapa ganha uma cópia datada ao lado, as flags de zona das casas são corrigidas (só os tiles "
                + "planejados mudam; se algo mais mudasse, nada é gravado) e o servidor liga de novo. Leva alguns minutos. "
                + "Veja antes em Ver correções de casas.", "Corrigir", true,
                () -> houseFix("Corrigir casas", HouseFixInfo.WRITE, 900)));
        b.addView(ui.evenRow(dry, fix));
        b.addView(ui.help("Ver correções de casas só lê o mapa: mostra quantos tiles de casa teriam a flag de zona corrigida "
                + "e o que fica para uma pessoa (casa sem porta, tamanho, andares), que nenhum botão muda. Corrigir casas "
                + "reinicia o servidor."), ui.gap(8));
        add(c, 0);
    }

    private void houseFix(String what, String args, int timeout) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, timeout, f -> {
            HouseFixInfo.Result r = HouseFixInfo.parse(f.raw);
            Friendly shown = r == null ? f
                    : new Friendly(f.ok, f.ok ? what + ": feito" : what + ": não foi", HouseFixInfo.summary(r), f.raw);
            result.show(what, shown);
            a.snack(what + ": " + (f.ok ? "feito" : f.title), f.ok);
        });
    }

    // O953: the house item store (tile_store) against the installed map (chaos-ctl.sh house-store-check): the rows a map
    // swap left without a house tile, read only; the rescue plan; the rescue into the owners' mailboxes (server stopped)
    private void buildHouseStore() {
        MaterialCardView c = ui.titledCard("Itens das casas");
        LinearLayout b = Ui.body(c);
        MaterialButton check = ui.secondary("Ver itens das casas", 0);
        check.setOnClickListener(v -> houseStore("Ver itens das casas", HouseStoreInfo.CHECK, 600));
        MaterialButton plan = ui.secondary("Plano de resgate", 0);
        plan.setOnClickListener(v -> houseStore("Plano de resgate", HouseStoreInfo.PLAN, 600));
        b.addView(ui.evenRow(check, plan));
        MaterialButton rescue = ui.primary("Resgatar itens", 0);
        rescue.setOnClickListener(v -> a.confirm("Resgatar os itens das casas?", "Se o servidor estiver ligado, ele para (os "
                + "jogadores caem, tudo é salvo). Os itens das linhas órfãs vão para a caixa de correio do dono numa "
                + "transação só: cada linha só sai junto com os itens colocados. Móveis e casas sem dono ficam para uma "
                + "pessoa. O servidor liga de novo se estava ligado. Veja antes em Plano de resgate.", "Resgatar", true,
                () -> houseStore("Resgatar itens", HouseStoreInfo.RESCUE, 900)));
        b.addView(rescue, ui.gap(4));
        b.addView(ui.help("Depois de trocar o mapa e ANTES de ligar o servidor nele: o servidor apaga na primeira gravação os "
                + "itens de casas e tiles que o mapa não tem mais, sem avisar ninguém. Ver itens das casas só lê."), ui.gap(8));
        add(c, 0).more(rescue);
    }

    private void houseStore(String what, String args, int timeout) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, timeout, f -> {
            HouseStoreInfo.Result r = HouseStoreInfo.parse(f.raw);
            Friendly shown = r == null ? f
                    : new Friendly(f.ok, f.ok ? what + ": feito" : what + ": não foi", HouseStoreInfo.summary(r), f.raw);
            result.show(what, shown);
            a.snack(what + ": " + (f.ok ? "feito" : f.title), f.ok);
        });
    }

    // the whole map explored in the beta (O1254, chaos-ctl.sh revealmap-build / revealmap-status): made by itself at every server update and
    // world install, the button is for a file that is missing or old
    private void buildRevealMap() {
        MaterialCardView c = ui.titledCard("Mapa revelado (beta)");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("Durante o beta todo jogador vê o mapa inteiro já explorado, no minimapa e na janela do mapa. O arquivo é feito sozinho "
                + "em cada atualização do servidor e em cada mundo instalado. Montar agora refaz o arquivo sem reiniciar o jogo. "
                + "Para desligar: beta_config.lua, revealMap = false."));
        MaterialButton status = ui.secondary("Estado do mapa", R.drawable.ic_refresh);
        status.setOnClickListener(v -> ctl("Mapa revelado", "revealmap-status", 30, null));
        MaterialButton build = ui.secondary("Montar agora", 0);
        build.setOnClickListener(v -> ctl("Montar o mapa revelado", "revealmap-build --force", 600, null));
        b.addView(ui.evenRow(status, build), ui.gap(4));
        add(c, R.drawable.ic_search);
    }

    // the world map of the website (O1351, chaos-ctl.sh worldmap-build / worldmap-status): drawn by itself like the one above
    private void buildSiteMap() {
        MaterialCardView c = ui.titledCard("Mapa do site");
        LinearLayout b = Ui.body(c);
        b.addView(ui.help("O mapa do mundo que os jogadores veem no site. Ele é desenhado sozinho em cada atualização do servidor e em cada mundo "
                + "instalado. Desenhar agora refaz tudo sem reiniciar o jogo e leva uns dois minutos."));
        MaterialButton status = ui.secondary("Estado do mapa", R.drawable.ic_refresh);
        status.setOnClickListener(v -> ctl("Mapa do site", "worldmap-status", 30, null));
        MaterialButton build = ui.secondary("Desenhar agora", 0);
        build.setOnClickListener(v -> ctl("Desenhar o mapa do site", "worldmap-build --force", 900, null));
        b.addView(ui.evenRow(status, build), ui.gap(4));
        add(c, R.drawable.ic_search);
    }

    // O963: a generated world (world_gen.py) in place of the base map (chaos-ctl.sh world-status / world-install /
    // world-revert): the state and the worlds on the VPS, the checks without writing, the install (the server stays
    // stopped for the house item store and the wipe), the way back to the map before
    private void buildWorld() {
        MaterialCardView c = ui.titledCard("Mundo gerado");
        LinearLayout b = Ui.body(c);
        TextInputLayout name = ui.field("Mundo", "A pasta do mundo em CHAOS_ROOT/worlds. Toque em Ver estado para a lista.",
                "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        b.addView(name);
        MaterialButton status = ui.secondary("Ver estado", 0);
        status.setOnClickListener(v -> world("Mundo: estado", WorldInfo.STATUS, 60, r -> {
            if (r != null && r.available.size() == 1 && Ui.value(name).trim().isEmpty()) {
                Ui.setValue(name, r.available.get(0));
            }
        }));
        MaterialButton dry = ui.secondary("Conferir mundo", 0);
        dry.setOnClickListener(v -> {
            String cmd = WorldInfo.install(Ui.value(name), false);
            if (cmd == null) {
                name.setError("O nome de uma pasta, ex.: realms.");
                return;
            }
            name.setError(null);
            world("Conferir mundo", cmd, 900, null);
        });
        b.addView(ui.evenRow(status, dry));
        MaterialButton fetch = ui.secondary("Baixar mundo", 0);
        fetch.setOnClickListener(v -> {
            String cmd = WorldInfo.fetch(Ui.value(name));
            if (cmd == null) {
                name.setError("O nome de uma pasta, ex.: campanha.");
                return;
            }
            name.setError(null);
            ctl("Baixar mundo", cmd, 1800, null);
        });
        b.addView(fetch, ui.gap(4));
        MaterialButton install = ui.primary("Instalar mundo", 0);
        install.setOnClickListener(v -> {
            String cmd = WorldInfo.install(Ui.value(name), true);
            if (cmd == null) {
                name.setError("O nome de uma pasta, ex.: realms.");
                return;
            }
            name.setError(null);
            a.confirm("Instalar o mundo " + Ui.value(name).trim() + "?", "O servidor para (os jogadores caem, tudo é salvo) "
                    + "e o mapa base sai do config.lua. Os eventos do mapa base que usam posições dele são desligados. "
                    + "O servidor FICA DESLIGADO: rode Itens das casas e, pelo shell da VPS, "
                    + "o wipe de lançamento antes de ligar. Os arquivos trocados vão para world-backups. Veja antes em Conferir mundo.",
                    "Instalar", true, () -> world("Instalar mundo", cmd, 1200, null));
        });
        MaterialButton revert = ui.secondary("Voltar ao mapa anterior", 0);
        revert.setOnClickListener(v -> a.confirm("Voltar ao mapa anterior?", "O servidor para, o config.lua volta ao mapa de "
                + "antes do mundo, os eventos do mapa base voltam e o servidor liga de novo se estava ligado. Os arquivos do "
                + "mundo ficam.", "Voltar", true,
                () -> world("Voltar ao mapa anterior", WorldInfo.REVERT, 600, null)));
        b.addView(ui.evenRow(install, revert), ui.gap(4));
        b.addView(ui.help("Um mundo de world_gen.py no lugar do mapa base (O963). Baixar mundo traz a pasta do release "
                + "world-NOME do repositório (precisa do token do GitHub). Conferir mundo só lê: confere o mapa, as "
                + "casas e as grades das instâncias. Passos que mexem nas posições do mapa base ficam de fora no mundo novo. "
                + "Instalar mundo também desliga os eventos do mapa base, mesmo num mundo já instalado."),
                ui.gap(8));
        add(c, 0).more((View) install.getParent());
    }

    private void world(String what, String args, int timeout, java.util.function.Consumer<WorldInfo.Result> then) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, timeout, f -> {
            WorldInfo.Result r = WorldInfo.parse(f.raw);
            Friendly shown = r == null ? f
                    : new Friendly(f.ok, f.ok ? what + ": feito" : what + ": não foi", WorldInfo.summary(r), f.raw);
            result.show(what, shown);
            a.snack(what + ": " + (f.ok ? "feito" : f.title), f.ok);
            if (then != null) {
                then.accept(r);
            }
        });
    }

    // O864: the weekly Frontier swap of the Realm War (chaos-ctl.sh realmwar-swap): the zones whose owner changed at the
    // week turn take the other side's version; the dry run reads the map, the swap stops the server, keeps a dated copy of
    // the map, writes the zone tiles (map_write_guard.py) and starts the server again. Refused while the war is off.
    private void buildRealmSwap() {
        MaterialCardView c = ui.titledCard("Guerra dos Reinos");
        LinearLayout b = Ui.body(c);
        MaterialButton dry = ui.secondary("Ver troca da Fronteira", 0);
        dry.setOnClickListener(v -> realmSwap("Ver troca da Fronteira", RealmSwapInfo.DRY_RUN, 600));
        MaterialButton swap = ui.primary("Trocar a Fronteira", 0);
        swap.setOnClickListener(v -> a.confirm("Trocar as zonas da Fronteira?", "As zonas que mudaram de dono na virada da "
                + "semana ganham a versão do outro lado. Se alguma mudou, o servidor para (os jogadores caem, tudo é salvo), "
                + "o mapa ganha uma cópia datada ao lado, só os tiles das zonas mudam e o servidor liga de novo. Sem zona "
                + "para trocar, nada para. Veja antes em Ver troca da Fronteira.", "Trocar", true,
                () -> realmSwap("Trocar a Fronteira", RealmSwapInfo.WRITE, 900)));
        b.addView(ui.evenRow(dry, swap));
        b.addView(ui.help("Toda segunda depois das 06:00 (virada da semana). Só funciona com a Guerra dos Reinos ligada "
                + "(realmwar_config.lua enabled = true); desligada, o botão só avisa e não faz nada."), ui.gap(8));
        add(c, 0);
    }

    private void realmSwap(String what, String args, int timeout) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, timeout, f -> {
            RealmSwapInfo.Result r = RealmSwapInfo.parse(f.raw);
            Friendly shown = r == null ? f
                    : new Friendly(f.ok, f.ok ? what + ": feito" : what + ": não foi", RealmSwapInfo.summary(r), f.raw);
            result.show(what, shown);
            a.snack(what + ": " + (f.ok ? "feito" : f.title), f.ok);
        });
    }

    // O765: the spawn data of the loaded map (chaos-ctl.sh spawn-data): the bounty pool, the bestiary spawns and the map
    // markers made again after a map or spawn change; the dry run compares, Gravar writes (the scripts read them at a start)
    private void buildSpawnData() {
        MaterialCardView c = ui.titledCard("Dados de spawn");
        LinearLayout b = Ui.body(c);
        MaterialButton dry = ui.secondary("Ver dados de spawn", 0);
        dry.setOnClickListener(v -> spawnData("Ver dados de spawn", SpawnDataInfo.DRY_RUN, 300));
        MaterialButton write = ui.primary("Gravar dados de spawn", 0);
        write.setOnClickListener(v -> a.confirm("Gravar os dados de spawn?", "Refaz o quadro de caçadas (bounty), o "
                + "bestiário e os marcadores do mapa a partir do mapa carregado. O servidor continua ligado; vale no próximo "
                + "reinício. A cópia antiga fica ao lado (.before-spawn-data).", "Gravar", false,
                () -> spawnData("Gravar dados de spawn", SpawnDataInfo.WRITE, 600)));
        b.addView(ui.evenRow(dry, write));
        b.addView(ui.help("Depois de colocar áreas novas no mapa ou mudar spawns (a documentação pede gen_bounty_pool.py, "
                + "gen_bestiary_spawns.py e gen_poi.py na VPS): este botão faz os três. Atualizar servidor põe de volta a "
                + "cópia do repositório: o resultado avisa quando ela está atrasada."), ui.gap(8));
        add(c, 0);
    }

    private void spawnData(String what, String args, int timeout) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, timeout, f -> {
            String s = SpawnDataInfo.summary(f.raw);
            Friendly shown = s == null ? f : new Friendly(f.ok, f.ok ? what + ": feito" : what + ": não foi", s, f.raw);
            result.show(what, shown);
            a.snack(what + ": " + (f.ok ? "feito" : f.title), f.ok);
        });
    }

    // O765: reload ONE config table into the running game (chaos-ctl.sh reload-files / reload-file ACTOR CONFIG, the panel
    // action server.reload_file as the admin character of Config)
    private void buildReloadFile() {
        MaterialCardView c = ui.titledCard("Recarregar uma tabela");
        LinearLayout b = Ui.body(c);
        TextInputLayout name = ui.field("Tabela", "Ex.: pace_config. Toque em Listar para ver os nomes.", "",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        b.addView(name);
        MaterialButton list = ui.secondary("Listar", R.drawable.ic_search);
        list.setOnClickListener(v -> a.ctlAction("reload-files", 30, f -> {
            java.util.List<String> names = StaffInfo.configs(f.raw);
            if (!f.ok || names.isEmpty()) {
                result.show("Tabelas", f);
                return;
            }
            String[] items = names.toArray(new String[0]);
            new com.google.android.material.dialog.MaterialAlertDialogBuilder(a).setTitle("Tabelas de configuração")
                    .setItems(items, (d, i) -> Ui.setValue(name, items[i])).setNegativeButton("Cancelar", null).show();
        }));
        MaterialButton go = ui.primary("Recarregar", R.drawable.ic_refresh);
        go.setOnClickListener(v -> {
            String n = Ui.value(name).trim();
            String cmd = StaffInfo.reloadFile(a.store.actor(), n);
            if (n.isEmpty() || cmd == null) {
                if (!StaffInfo.validName(a.store.actor())) {
                    a.snack("Defina o personagem admin na aba Config.", false);
                } else {
                    name.setError("Um nome como pace_config.");
                }
                return;
            }
            name.setError(null);
            a.confirm("Recarregar " + n + "?", "Lê de novo só esta tabela no jogo, sem /reload e sem reiniciar. Roda como o "
                    + "personagem admin da aba Config (grupo 6).", "Recarregar", false,
                    () -> ctl("Recarregar " + n, cmd, 40, null));
        });
        b.addView(ui.evenRow(list, go), ui.gap(8));
        b.addView(ui.help("Para mudar um número de config sem reiniciar o servidor. Um arquivo de script (não _config) "
                + "precisa de reinício."), ui.gap(8));
        add(c, R.drawable.ic_refresh);
    }

    private void update(TextInputLayout tag, String mode) {
        String t = Ui.value(tag);
        if (t.isEmpty()) {
            tag.setError("Digite a versão (tag).");
            return;
        }
        tag.setError(null);
        boolean now = mode.equals("now");
        a.confirm("Atualizar para " + t + "?", now ? "O servidor para agora, atualiza e liga de novo."
                        : "A atualização acontece no próximo save diário.", now ? "Atualizar agora" : "Agendar", now,
                () -> ctl("Atualizar para " + t, "update " + Ssh.sq(t) + " " + mode, 30, null));
    }

    private void ctl(String what, String args, int timeout, Runnable onOk) {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        result.running(what);
        a.ctlAction(args, timeout, f -> {
            result.show(what, f);
            a.snack(what + ": " + (f.ok ? "feito" : f.title), f.ok);
            if (f.ok && onOk != null) {
                onOk.run();
            }
        });
    }

    // ------------------------------------------------------------------------------------------------ catalog

    private void loadCachedCatalog() {
        try {
            flatten(new JSONObject(a.store.get("catalog", "{}")));
        } catch (Exception e) {
            catalog = new JSONArray();
        }
        catInfo.setText(catalog.length() == 0
                ? "Lista vazia: toque em Atualizar lista. O personagem admin precisa existir e ter grupo de admin."
                : catalog.length() + " comandos (lista guardada).");
        fillList();
    }

    private void flatten(JSONObject o) throws Exception {
        JSONArray flat = new JSONArray();
        JSONArray cats = o.getJSONArray("categories");
        for (int i = 0; i < cats.length(); i++) {
            JSONObject c = cats.getJSONObject(i);
            JSONArray acts = c.getJSONArray("actions");
            for (int j = 0; j < acts.length(); j++) {
                JSONObject act = acts.getJSONObject(j);
                act.put("cat", c.optString("label", c.optString("id")));
                flat.put(act);
            }
        }
        catalog = flat;
    }

    private boolean needActor() {
        if (a.store.actor().isEmpty()) {
            a.snack("Defina o personagem admin na aba Config.", false);
            return true;
        }
        return false;
    }

    private void fetchCatalog() {
        if (!a.store.configured()) {
            a.snack("Configure o servidor na aba Config.", false);
            return;
        }
        if (needActor()) {
            return;
        }
        catInfo.setText("Pedindo a lista ao jogo (até 15 s)…");
        a.remote(a.ctl("catalog " + Ssh.sq(a.store.actor())), 40, (r, e) -> {
            Friendly f = e != null ? Friendly.ofException(e) : Friendly.ofResult(r.out, r.code);
            if (f.ok) {
                try {
                    String t = r.out.trim();
                    JSONObject o = new JSONObject(t.substring(t.indexOf('{')));
                    flatten(o);
                    a.store.put("catalog", o.toString());
                    catInfo.setText(catalog.length() + " comandos (grupo " + o.optInt("group") + ").");
                    fillList();
                    return;
                } catch (Exception ex) {
                    f = Friendly.fail("Resposta inesperada", "O jogo respondeu algo que não é a lista.", r.out);
                }
            }
            catInfo.setText("Sem lista: " + f.title + ".");
            result.show("Atualizar lista", f);
        });
    }

    private void fillList() {
        list.removeAllViews();
        String q = Ui.value(search).toLowerCase(Locale.ROOT);
        Map<String, List<JSONObject>> groups = new LinkedHashMap<>();
        for (int i = 0; i < catalog.length(); i++) {
            JSONObject act = catalog.optJSONObject(i);
            if (act == null) {
                continue;
            }
            String hay = (act.optString("cat") + " " + act.optString("name") + " " + act.optString("id") + " "
                    + act.optString("description")).toLowerCase(Locale.ROOT);
            if (!q.isEmpty() && !hay.contains(q)) {
                continue;
            }
            groups.computeIfAbsent(act.optString("cat"), k -> new ArrayList<>()).add(act);
        }
        if (groups.isEmpty()) {
            list.addView(a.emptyLine(catalog.length() == 0 ? "Nenhum comando ainda" : "Nada encontrado para \"" + q + "\"."));
            return;
        }
        for (Map.Entry<String, List<JSONObject>> g : groups.entrySet()) {
            final String cat = g.getKey();
            final boolean expanded = !q.isEmpty() || open.contains(cat);
            MaterialCardView card = ui.card();
            LinearLayout b = Ui.body(card);
            b.setPadding(0, 0, 0, 0);
            LinearLayout header = ui.row();
            header.setPadding(ui.dp(16), ui.dp(12), ui.dp(16), ui.dp(12));
            TextView name = ui.title(cat);
            name.setTextSize(14);
            header.addView(name, Ui.weight(1f));
            TextView count = ui.hint(String.valueOf(g.getValue().size()));
            header.addView(count);
            ImageView chev = new ImageView(a);
            chev.setImageResource(R.drawable.ic_chevron);
            chev.setColorFilter(ui.muted);
            chev.setScaleType(ImageView.ScaleType.CENTER);
            chev.setRotation(expanded ? 180f : 0f);
            chev.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            LinearLayout.LayoutParams chevLp = new LinearLayout.LayoutParams(ui.dp(24), ui.dp(24));
            chevLp.leftMargin = ui.dp(8);
            header.addView(chev, chevLp);
            header.setOnClickListener(v -> {
                if (!open.remove(cat)) {
                    open.add(cat);
                }
                fillList();
            });
            b.addView(header);
            if (expanded) {
                for (JSONObject act : g.getValue()) {
                    b.addView(ui.divider());
                    b.addView(actionRow(act));
                }
            }
            list.addView(card, ui.gap(8));
        }
    }

    private View actionRow(JSONObject act) {
        LinearLayout row = ui.column();
        row.setPadding(ui.dp(16), ui.dp(12), ui.dp(16), ui.dp(12));
        android.util.TypedValue tv = new android.util.TypedValue();
        a.getTheme().resolveAttribute(android.R.attr.selectableItemBackground, tv, true);
        row.setBackgroundResource(tv.resourceId);
        LinearLayout top = ui.row();
        TextView n = ui.text(act.optString("name"));
        n.setTypeface(Ui.MEDIUM);
        top.addView(n, Ui.weight(1f));
        if (act.optBoolean("dangerous")) {
            // a quiet word, not a pill: the confirmation dialog does the warning
            TextView tag = new TextView(a);
            tag.setText("perigoso");
            tag.setTextSize(12);
            tag.setTextColor(ui.error);
            tag.setPadding(ui.dp(8), 0, 0, 0);
            top.addView(tag);
        }
        row.addView(top);
        String d = act.optString("description");
        if (!d.isEmpty()) {
            TextView dt = ui.hint(d);
            dt.setMaxLines(2);
            row.addView(dt);
        }
        row.setOnClickListener(v -> actionForm(act));
        return row;
    }

    private void actionForm(final JSONObject act) {
        final JSONArray params = act.optJSONArray("params") == null ? new JSONArray() : act.optJSONArray("params");
        final View[] inputs = new View[params.length()];
        final String[] picked = new String[params.length()];
        LinearLayout box = ui.column();
        box.setPadding(ui.dp(24), ui.dp(4), ui.dp(24), 0);
        if (!act.optString("description").isEmpty()) {
            box.addView(ui.hint(act.optString("description")));
        }
        if (params.length() == 0) {
            box.addView(ui.text("Sem parâmetros"), ui.gap(8));
        }
        for (int i = 0; i < params.length(); i++) {
            final int idx = i;
            JSONObject p = params.optJSONObject(i);
            if (p == null) {
                p = new JSONObject();
            }
            String type = p.optString("type", "string");
            String lab = p.optString("label", p.optString("name")) + (p.optBoolean("required") ? " *" : "");
            String hint = p.optString("hint", "");
            String def = p.isNull("default") || !p.has("default") ? "" : String.valueOf(p.opt("default"));
            if (type.equals("bool")) {
                MaterialCheckBox cb = new MaterialCheckBox(a);
                cb.setText(lab + (hint.isEmpty() ? "" : " (" + hint + ")"));
                cb.setTextColor(ui.text);
                cb.setChecked(def.equals("true") || def.equals("1"));
                inputs[i] = cb;
                box.addView(cb, ui.gap(8));
            } else if (type.equals("select")) {
                final JSONArray opts = p.optJSONArray("options") == null ? new JSONArray() : p.optJSONArray("options");
                final String[] labels = new String[opts.length()];
                final String[] values = new String[opts.length()];
                for (int k = 0; k < opts.length(); k++) {
                    Object o = opts.opt(k);
                    if (o instanceof JSONObject) {
                        values[k] = String.valueOf(((JSONObject) o).opt("value"));
                        labels[k] = ((JSONObject) o).optString("label", values[k]);
                    } else {
                        values[k] = String.valueOf(o);
                        labels[k] = values[k];
                    }
                    if (picked[i] == null && (def.isEmpty() || def.equals(values[k]))) {
                        picked[i] = values[k];
                    }
                }
                TextView l = ui.hint(lab + (hint.isEmpty() ? "" : " (" + hint + ")"));
                box.addView(l, ui.gap(12));
                final MaterialButton pick = ui.secondary("Escolher", R.drawable.ic_chevron);
                pick.setIconGravity(MaterialButton.ICON_GRAVITY_TEXT_END);
                for (int k = 0; k < values.length; k++) {
                    if (values[k].equals(picked[i])) {
                        pick.setText(labels[k]);
                    }
                }
                pick.setOnClickListener(v -> new MaterialAlertDialogBuilder(a).setTitle(lab)
                        .setItems(labels, (d, which) -> {
                            picked[idx] = values[which];
                            pick.setText(labels[which]);
                        }).show());
                inputs[i] = pick;
                box.addView(pick, Ui.matchWrap());
            } else {
                int it = InputType.TYPE_CLASS_TEXT;
                if (type.equals("int")) {
                    it = InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_SIGNED;
                } else if (type.equals("text")) {
                    it = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE;
                }
                String help = hint.isEmpty() ? (type.equals("pos") ? "x,y,z" : "") : hint;
                TextInputLayout f = ui.field(lab, help, def, it);
                inputs[i] = f;
                box.addView(f, ui.gap(12));
            }
        }
        final boolean risky = act.optBoolean("dangerous") || act.optBoolean("confirm");
        ScrollView sv = new ScrollView(a);
        sv.addView(box);
        final String title = act.optString("cat") + " › " + act.optString("name");
        androidx.appcompat.app.AlertDialog dlg = new MaterialAlertDialogBuilder(a).setTitle(act.optString("name"))
                .setView(sv).setNegativeButton("Cancelar", null).setPositiveButton("Executar", null).show();
        dlg.getButton(androidx.appcompat.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            JSONObject data = new JSONObject();
            try {
                for (int i = 0; i < params.length(); i++) {
                    JSONObject p = params.optJSONObject(i);
                    if (p == null) {
                        continue;
                    }
                    String type = p.optString("type", "string");
                    String name = p.optString("name");
                    if (type.equals("bool")) {
                        data.put(name, ((CheckBox) inputs[i]).isChecked());
                    } else if (type.equals("select")) {
                        if (picked[i] != null) {
                            data.put(name, picked[i]);
                        }
                    } else {
                        TextInputLayout f = (TextInputLayout) inputs[i];
                        String val = Ui.value(f);
                        f.setError(null);
                        if (val.isEmpty()) {
                            if (p.optBoolean("required")) {
                                f.setError("Obrigatório.");
                                return;
                            }
                            continue;
                        }
                        if (type.equals("int")) {
                            try {
                                data.put(name, Long.parseLong(val));
                            } catch (NumberFormatException e) {
                                f.setError("Precisa ser um número inteiro.");
                                return;
                            }
                        } else {
                            data.put(name, val);
                        }
                    }
                }
            } catch (Exception e) {
                a.snack("Valor inválido: " + e.getMessage(), false);
                return;
            }
            dlg.dismiss();
            final String json = data.toString();
            Runnable go = () -> runAction(act.optString("id"), json, title);
            if (risky) {
                a.confirm(act.optBoolean("dangerous") ? "Ação perigosa" : "Confirmar",
                        "Executar " + title + "?\n\n" + json, "Executar", act.optBoolean("dangerous"), go);
            } else {
                go.run();
            }
        });
    }

    private void runAction(String id, String json, String title) {
        if (needActor()) {
            return;
        }
        result.running(title);
        a.remote(a.ctl("panel " + Ssh.sq(a.store.actor()) + " " + Ssh.sq(id) + " " + Ssh.sq(json)), 40, (r, e) -> {
            Friendly f = e != null ? Friendly.ofException(e) : Friendly.ofResult(r.out, r.code);
            if (f.ok) {
                try {
                    String t = r.out.trim();
                    JSONObject res = new JSONObject(t.substring(t.indexOf('{')));
                    StringBuilder sb = new StringBuilder(res.optString("message"));
                    JSONArray lines = res.optJSONArray("lines");
                    for (int i = 0; lines != null && i < lines.length(); i++) {
                        sb.append('\n').append(lines.optString(i));
                    }
                    f = res.optBoolean("ok") ? Friendly.ok("Feito", sb.toString().trim(), r.out)
                            : Friendly.fail("O jogo recusou", sb.toString().trim(), r.out);
                } catch (Exception ex) {
                    f = Friendly.ok("Feito", r.out.trim(), r.out);
                }
            }
            result.show(title, f);
            a.snack(title + ": " + (f.ok ? "feito" : f.title), f.ok);
        });
    }
}
