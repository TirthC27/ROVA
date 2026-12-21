package com.rova.feature.footprints

import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.Dialog
import androidx.hilt.navigation.compose.hiltViewModel
import coil3.compose.AsyncImage
import com.rova.core.brand.*
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.designsystem.theme.RovaPalettes
import com.rova.core.network.dto.*
import com.rova.core.ui.AtlasLandscape
import com.rova.core.ui.LeafPrint
import com.rova.core.ui.atlasPaper
import java.text.NumberFormat

private fun Int.points() = NumberFormat.getIntegerInstance().format(this) + " points"

@Composable
fun PointsWalletScreen(onBack: () -> Unit, onSignIn: () -> Unit) {
    val model: RewardViewModel = hiltViewModel()
    var ledger by remember { mutableStateOf(false) }
    if (ledger) {
        BackHandler { ledger = false }
        PointsLedgerScreen({ ledger = false }, onSignIn)
    } else RewardCatalogue(model.data, model.busy, model.error, model.completed, onBack, {
        if (model.auth) onSignIn() else model.retry()
    }, { ledger = true }, { model.completed = null }, model::order)
}

private fun RewardViewModel.order(item: RewardDto, shipping: String?, pages: List<List<Uri>>?) =
    submit(item, shipping, pages)

@Composable
fun RewardCatalogue(
    data: RewardCatalogueDto?, busy: Boolean, error: String?, success: String?,
    back: () -> Unit, retry: () -> Unit, ledger: () -> Unit, dismiss: () -> Unit,
    redeem: (RewardDto, String?, List<List<Uri>>?) -> Unit,
) {
    val c = RovaTheme.colors
    val paper = if (c.isDark) c.background else RovaPalettes.BeachLight.background
    val type = RovaTheme.typography
    var detail by remember { mutableStateOf<RewardDto?>(null) }
    var history by remember { mutableStateOf(false) }
    LaunchedEffect(success, data) { if (success != null || data == null) detail = null }
    BoxWithConstraints(Modifier.fillMaxSize().background(paper).atlasPaper(c.primary).statusBarsPadding()) {
        val viewport = maxHeight
        val small = maxHeight < 730.dp
        val row = if (small) 89.dp else 101.dp
        val intro = if (small) 185.dp else 242.dp
        val ink = c.textPrimary
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState())) {
            Row(Modifier.fillMaxWidth().height(65.dp).padding(horizontal = 13.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton(back) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = c.primary) }
                Text("Rewards", Modifier.weight(1f).padding(start = 6.dp), style = type.title, fontWeight = FontWeight.Bold, color = ink)
                RovaBrandLockup(Modifier.padding(end = 10.dp), height = 19.dp, decorative = false, clearSpace = 0.dp)
            }
            if (data == null && busy) Box(Modifier.fillMaxWidth().height(180.dp), Alignment.Center) { CircularProgressIndicator() }
            if (error != null) TextButton(retry, Modifier.fillMaxWidth()) { Text("$error  Retry") }
            if (data != null) {
                Box(Modifier.fillMaxWidth().heightIn(min = intro)) {
                    AtlasLandscape(Modifier.fillMaxWidth().height(if (small) 97.dp else 126.dp).align(Alignment.BottomCenter)
                        .clip(androidx.compose.foundation.shape.GenericShape { size, _ ->
                            val w = size.width
                            val h = size.height
                            lineTo(w, 0f)
                            lineTo(w, h * .5f)
                            cubicTo(w*.61f,h*1.42f,w*.45f,h*.55f,0f,h*.95f)
                            close()
                        }))
                    Row(Modifier.padding(start = 32.dp, top = if (small) 22.dp else 51.dp, end = 12.dp, bottom = 74.dp)
                        .clickable { history = true }, verticalAlignment = Alignment.CenterVertically) {
                        LeafPrint(Modifier.size(31.dp, 44.dp))
                        Spacer(Modifier.padding(horizontal = 17.dp).width(1.dp).height(59.dp).background(c.primary.copy(.62f)))
                        Column {
                            Text(buildAnnotatedString {
                                withStyle(SpanStyle(fontSize = 36.sp)) { append(NumberFormat.getIntegerInstance().format(data.balance)) }
                                append(" points")
                            }, color = c.primaryStrong, style = type.title.copy(fontSize = 25.sp, lineHeight = 43.sp), fontWeight = FontWeight.Bold)
                            Text("1 point per footprint · 10 per referral", style = type.labelSmall, color = ink)
                        }
                    }
                }
                data.items.sortedBy { it.price }.forEach { item ->
                    Row(Modifier.fillMaxWidth().heightIn(min = row).clickable(enabled = !busy) { detail = item }
                        .padding(horizontal = 14.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                        Product(item.code, Modifier.width(if (small) 93.dp else 102.dp).aspectRatio(1.28f))
                        Column(Modifier.weight(1f).padding(horizontal = 10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(item.title, color = ink, style = type.label.copy(fontSize = 15.sp), fontWeight = FontWeight.Bold)
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                LeafPrint(Modifier.size(12.dp,18.dp))
                                Text(item.price.points(), Modifier.padding(start = 5.dp), color = ink, style = type.label)
                            }
                            if (item.code == "book") Text("Your photos · Up to 25 pages", color = ink, style = type.labelSmall.copy(fontSize = 10.sp, lineHeight = 13.sp))
                        }
                        val eligible = item.available && data.balance >= item.price
                        val pill = if (eligible) Modifier.background(c.primary, CircleShape) else
                            Modifier.border(1.dp, c.primary.copy(if (item.available) 1f else .4f), CircleShape)
                        Box(pill.width(94.dp).heightIn(min = 34.dp), Alignment.Center) {
                            Text(item.action(data.balance, busy), style = type.labelSmall, fontWeight = FontWeight.Bold,
                                color = if (eligible) c.onPrimary else ink)
                        }
                    }
                    HorizontalDivider(Modifier.padding(horizontal = 21.dp), color = c.primary.copy(.13f))
                }
                Box(Modifier.fillMaxWidth().height((viewport - intro - row*4 - 69.dp).coerceAtLeast(52.dp))) {
                    AtlasLandscape(Modifier.matchParentSize(), footer = true)
                    TextButton({ history = true }, Modifier.align(Alignment.TopCenter).navigationBarsPadding()) { Text("History", style = type.labelSmall, color = ink) }
                }
            }
        }
    }
    if (history && data != null) RewardDialog({ history = false }) {
        Text("Reward history", style = type.title)
        Text("Reserved · ${data.reserved.points()}")
        if (data.history.isEmpty()) Text("No redemptions yet.")
        data.history.forEach { Text("${it.title} · ${it.price.points()} · ${it.status.replace('_',' ')}") }
        TextButton({ history = false; ledger() }) { Text("Points ledger") }
    }
    if (success != null) RewardDialog(dismiss) { Text(success, style = type.titleSmall) }
    val item = detail
    if (item != null && data != null && success == null) {
        RewardDetails(item, data.balance, busy, error, retry, { detail = null }, redeem)
    }
}

@Composable
private fun Product(code: String, modifier: Modifier) {
    val id = when (code) {
        "plus" -> R.drawable.reward_plus
        "bag" -> R.drawable.reward_bag
        "book" -> R.drawable.reward_book
        "hotel" -> R.drawable.reward_hotel
        else -> return
    }
    Box(modifier.clip(RoundedCornerShape(17.dp)), Alignment.Center) {
        Image(painterResource(id), null, Modifier.matchParentSize(), contentScale = ContentScale.Crop)
        if (code == "plus") RovaPlusLockup(height = 9.dp, treatment = RovaBrandTreatment.Reversed, clearSpace = 0.dp)
        if (code == "bag") RovaWordmark(Modifier.offset(y = (-15).dp), height = 4.dp, clearSpace = 0.dp)
    }
}

@Composable
private fun RewardDialog(close: () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    val c = RovaTheme.colors
    Dialog(onDismissRequest = close) {
        Surface(shape = RoundedCornerShape(26.dp), color = if (c.isDark) c.surface else RovaPalettes.BeachLight.background,
            contentColor = c.textPrimary) {
            Column(Modifier.fillMaxWidth().atlasPaper(c.primary).verticalScroll(rememberScrollState()).padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)) { content() }
        }
    }
}

@Composable
private fun RewardDetails(item: RewardDto, balance: Int, busy: Boolean, error: String?, retry: () -> Unit,
                          close: () -> Unit, redeem: (RewardDto, String?, List<List<Uri>>?) -> Unit) {
    var address by remember { mutableStateOf("") }
    var pages by remember { mutableStateOf(listOf<List<Uri>>()) }
    var confirming by remember { mutableStateOf(false) }
    val shipping = item.code == "bag" || item.code == "book"
    val book = item.code == "book"
    val eligible = item.available && balance >= item.price
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(4)) { result ->
        if (result.isNotEmpty() && pages.size < 25) pages = pages + listOf(result)
    }
    RewardDialog({ if (!busy) close() }) {
        Product(item.code, Modifier.align(Alignment.CenterHorizontally).size(153.dp, 119.dp))
        Text(item.title, style = RovaTheme.typography.title)
        Text(item.conditions)
        Text("${item.price.points()} required · You have ${balance.points()}")
        if (balance < item.price) Text("${(item.price-balance).points()} still needed")
        if (!item.available) Text("Currently unavailable")
        if (eligible) {
            if (shipping) {
                if (confirming) Text(address)
                else OutlinedTextField(address, { address = it.take(600) }, label = { Text("Recipient and shipping address") })
            }
            if (book) {
                Text("Book preview · ${pages.size}/25 pages")
                pages.forEachIndexed { index, page ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("${index+1}")
                        page.forEachIndexed { i, uri ->
                            AsyncImage(uri, "Photo ${i+1}", Modifier.padding(3.dp).weight(1f).height(72.dp)
                                .clickable(enabled = !confirming) {
                                    val reordered = page.toMutableList().apply { add(0,removeAt(i)) }
                                    pages = pages.toMutableList().apply { set(index, reordered) }
                                }, contentScale = ContentScale.Fit)
                        }
                    }
                    if (!confirming) Row {
                        if (index > 0) TextButton({ pages = pages.toMutableList().apply { add(index-1, removeAt(index)) } }) { Text("Move up") }
                        TextButton({ pages = pages.filterIndexed { k,_ -> k != index } }) { Text("Remove page") }
                    }
                }
                if (!confirming && pages.size < 25) {
                    Text("Pick 1–4 photos per page. Tap a photo to move it first.")
                    TextButton({ picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) }) { Text("Add page") }
                }
            }
            if (confirming) Text("Reserve ${item.price.points()}?" + if (book) " Confirming uploads these photos for production." else "")
            if (error == null) {
                Button({
                    if (!confirming) confirming = true else redeem(item, address.takeIf { shipping }, pages.takeIf { book })
                }, enabled = !busy && (!shipping || address.isNotBlank()) && (!book || pages.isNotEmpty())) {
                    Text(when { busy -> "Processing"; !confirming -> "Redeem"; book -> "Confirm and upload"; else -> "Confirm redemption" })
                }
                if (confirming && !busy) TextButton({ confirming = false }) { Text("Edit") }
            } else {
                Text(error)
                TextButton({ close(); retry() }, enabled = !busy) { Text("Retry") }
            }
        }
        TextButton(close, enabled = !busy) { Text("Close") }
    }
}
