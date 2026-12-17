"""Assemble an isolated Android library from the pinned GPL Recompia source and verified runtime."""
from pathlib import Path
import shutil, sys, zipfile, xml.etree.ElementTree as ET

root = Path('android/app')
mod = root/'pokopia'
up = Path('../recompia/game-build/android/app')
src = mod/'src/main'
shutil.copytree(up/'src/main', src)
shutil.copytree(Path(sys.argv[1])/'android-project/app/src/main/java/org/libsdl',src/'java/org/libsdl')
with zipfile.ZipFile(sys.argv[2]) as apk:
    for name in apk.namelist():
        if name.startswith(('lib/arm64-v8a/', 'assets/')) and not name.endswith('/'):
            out = src/name.replace('lib/arm64-v8a/', 'jniLibs/arm64-v8a/',1)
            assert out.resolve().is_relative_to(src.resolve())
            out.parent.mkdir(parents=True,exist_ok=True)
            out.write_bytes(apk.read(name))
def edit(p,a,b):
    text=p.read_text()
    assert a in text,(p,a)
    p.write_text(text.replace(a,b))
def append(p,s):
    with p.open('a') as f: f.write('\n'+s+'\n')
append(root/'settings.gradle',"include ':pokopia'")
edit(root/'gradle.properties','android.useAndroidX=false','android.useAndroidX=true')
edit(root/'gradle.properties','-Xmx2g','-Xmx5g')
edit(root/'build.gradle',"id 'com.android.application' version '8.13.2'", """id 'com.android.application' version '8.13.2'
    id 'org.jetbrains.kotlin.android' version '2.4.10' apply false
    id 'org.jetbrains.kotlin.plugin.compose' version '2.4.10' apply false""")
edit(root/'build.gradle','useLegacyPackaging false','useLegacyPackaging true')
edit(root/'src/main/AndroidManifest.xml','android:extractNativeLibs="false"','android:extractNativeLibs="true"')
append(root/'build.gradle',"""dependencies { implementation project(':pokopia') }
android.androidResources.noCompress.add('pak')
android.packaging.jniLibs.keepDebugSymbols.add('**/*.so')
""")
deps=(up/'build.gradle.kts').read_text().split('dependencies {',1)[1].split('\n}',1)[0]
(mod/'build.gradle').write_text("""plugins {
    id 'com.android.library'
    id 'org.jetbrains.kotlin.android'
    id 'org.jetbrains.kotlin.plugin.compose'
}
android {
    namespace 'org.recompia.pkp'
    compileSdk 36
    defaultConfig {
        minSdk 31
        buildConfigField 'String','VERSION_NAME','"0.25.6"'
        buildConfigField 'boolean','SHOW_COOP','false'
        buildConfigField 'boolean','TEST_ENTRY_POINTS','false'
    }
    buildFeatures { compose true; buildConfig true }
    compileOptions { sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 }
}
kotlin { jvmToolchain(17) }
dependencies {
""" + deps.replace('debugImplementation','compileOnly') + '\n}\n')
android='http://schemas.android.com/apk/res/android'
ET.register_namespace('android',android)
a='{'+android+'}'
mf=src/'AndroidManifest.xml'
tree=ET.parse(mf)
top=tree.getroot()
app=top.find('application')
for node in list(top):
    if node!=app and (node.tag!='uses-permission' or node.get(a+'name')=='android.permission.REQUEST_INSTALL_PACKAGES'): top.remove(node)
app.attrib.clear()
for node in list(app):
    if node.tag in ('activity-alias','receiver'):
        app.remove(node)
        continue
    if node.get(a+'name')=='.GameActivity': node.set(a+'process',':pokopia_game')
    if node.get(a+'name')=='.ui.MainActivity':
        node.set(a+'theme','@style/Theme.AppCompat.DayNight.NoActionBar')
tree.write(mf,encoding='utf-8')
kt=src/'java/org/recompia/pkp'
edit(kt/'Paths.kt','Environment.getExternalStorageDirectory(), "Recompia"','Environment.getExternalStorageDirectory(), "PIKAMON-Pokopia"')
edit(kt/'overlay/TouchOverlay.kt','"org.recompia.pkp.MainActivity"','"org.recompia.pkp.ui.MainActivity"')
edit(kt/'update/Updater.kt','fun check(ctx: Context) {','fun check(ctx: Context) { return // updates belong to PIKAMON')
bridge=root/'src/main/java/dev/nxnative/android/PokopiaImport.java'
edit(bridge,'Cần Recompia cài riêng để biên dịch shader và chơi.','Biên dịch shader và chơi trong PIKAMON.')
edit(bridge,'new Intent(Intent.ACTION_MAIN).setClassName("org.recompia.pkp","org.recompia.pkp.MainActivity")','new Intent().setClassName(a,"org.recompia.pkp.ui.MainActivity")')
edit(bridge,'Hãy cài hoặc mở Recompia thủ công.','Không mở được mô-đun Pokopia.')
edit(bridge,'Mở Recompia','Mở Pokopia')
edit(bridge,'Trong Recompia','Trong mô-đun Pokopia')
edit(bridge,'new AlertDialog.Builder(a).setTitle("Pokopia','''new AlertDialog.Builder(a).setNeutralButton("Mở Pokopia",(d,w)->
            a.startActivity(new Intent().setClassName(a,"org.recompia.pkp.ui.MainActivity"))).setTitle("Pokopia''')
edit(kt/'build/BuildService.kt','packageManager.getLaunchIntentForPackage(packageName)','Intent(this, org.recompia.pkp.ui.MainActivity::class.java)')

# Home is built before the library scan, including on a fresh install.
home = bridge.with_name('MainActivity.java')
anchor = '        gameBox = new LinearLayout(this);'
assert home.read_text().count(anchor)==1
edit(home,anchor,'''        Ui.add(content, Ui.action(this, R.drawable.ic_add, "Pokopia", Ui.Kind.PRIMARY, v -> {
            new AlertDialog.Builder(this).setTitle("Pokopia 3.0.0")
                .setItems(new String[]{"Chọn tệp Pokopia .nup", "Mở Pokopia"}, (dialog, which) -> {
                    if (which == 1) {
                        startActivity(new Intent().setClassName(this, "org.recompia.pkp.ui.MainActivity"));
                    } else if (!Environment.isExternalStorageManager()) {
                        new AlertDialog.Builder(this).setTitle("Quyền truy cập tệp")
                            .setMessage("Để giải nén vào Download, hãy cho phép truy cập tất cả tệp rồi quay lại chọn Pokopia.")
                            .setPositiveButton("Mở cài đặt", (d, w) -> openAccessSettings())
                            .setNegativeButton("Hủy", null).show();
                    } else {
                        relinkFor = null;
                        pickNup();
                    }
                }).setNegativeButton("Hủy", null).show();
        }), 12);
''' + anchor)
