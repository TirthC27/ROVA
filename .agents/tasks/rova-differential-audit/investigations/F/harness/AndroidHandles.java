// Applies the Android creator-form handle rules to the corpus. The two regular expressions are read from the
// audited Kotlin source (CreatorViewModels.kt, `private val X` / `private val IG`), so the patterns are the real
// ones; the isHandle() wrapper logic is transliterated line by line from CreatorApplicationForm.isHandle and
// errors() (trim, removeSuffix("/") for https links, substringAfterLast('/'), removePrefix("@"), dot rules).
// Usage: java AndroidHandles.java <CreatorViewModels.kt> <corpus.json>
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

public class AndroidHandles {
    static String literal(String src, String name) {
        Matcher m = Pattern.compile("private val " + name + " = Regex\\(\"\"\"(.*?)\"\"\"\\)").matcher(src);
        if (!m.find()) throw new IllegalStateException("regex " + name + " not found");
        return m.group(1);
    }

    static String esc(String s) {
        return s.replace("\\", "\\\\").replace("\"", "\\\"");
    }

    public static void main(String[] a) throws Exception {
        String src = Files.readString(Path.of(a[0]));
        Pattern x = Pattern.compile(literal(src, "X"));
        Pattern ig = Pattern.compile(literal(src, "IG"));
        String json = Files.readString(Path.of(a[1])).trim();
        // corpus.json is a flat JSON array of strings without escapes other than \" and \\ (written by us).
        List<String> corpus = new ArrayList<>();
        Matcher m = Pattern.compile("\"((?:[^\"\\\\]|\\\\.)*)\"").matcher(json);
        while (m.find()) corpus.add(m.group(1).replace("\\\"", "\"").replace("\\\\", "\\"));
        for (String raw : corpus) {
            String v = raw.trim();
            // isHandle (Instagram)
            String profile = v.startsWith("https://") && v.endsWith("/") ? v.substring(0, v.length() - 1) : v;
            int slash = profile.lastIndexOf('/');
            String name = slash >= 0 ? profile.substring(slash + 1) : profile;
            if (name.startsWith("@")) name = name.substring(1);
            boolean igOk = ig.matcher(profile).matches() && !name.startsWith(".") && !name.endsWith(".") && !name.contains("..");
            boolean xOk = x.matcher(v).matches();
            System.out.println("{\"side\":\"android\",\"field\":\"instagram_handle\",\"value\":\"" + esc(raw) + "\",\"accepted\":" + igOk + "}");
            System.out.println("{\"side\":\"android\",\"field\":\"x_handle\",\"value\":\"" + esc(raw) + "\",\"accepted\":" + xOk + "}");
        }
        System.out.println("{\"side\":\"android\",\"patterns\":{\"X\":\"" + esc(x.pattern()) + "\",\"IG\":\"" + esc(ig.pattern()) + "\"}}");
    }
}
