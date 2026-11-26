#!/usr/bin/env ruby
# Runs on the macOS runner (gem xcodeproj, preinstalled with CocoaPods). Adds files the Linux side prepared to the Xcode project:
#   ruby integrate.rb <path/App.xcodeproj> <bundle_id> [--files a.swift,b.swift] [--resources PrivacyInfo.xcprivacy] [--widget DirName] [--group group.x]
require 'xcodeproj'
proj_path, bundle = ARGV[0], ARGV[1]
opt = ->(k) { i = ARGV.index(k); i ? ARGV[i + 1] : nil }
team = ENV['APPLE_TEAM_ID'] || 'D4SP4L6VA4'
p = Xcodeproj::Project.open(proj_path)
app = p.targets.find { |t| t.name == 'App' } or abort 'no App target'
root = p.main_group.find_subpath('App', true)
def add_file(group, target, rel, kind)
  ref = group.files.find { |f| f.path == File.basename(rel) } || group.new_reference(File.basename(rel))
  if kind == :src then target.source_build_phase.add_file_reference(ref, true) else target.resources_build_phase.add_file_reference(ref, true) end
end
(opt.('--files') || '').split(',').each do |f|
  sub = File.dirname(f) == '.' ? root : root.find_subpath(File.dirname(f), true)
  sub.set_source_tree('<group>'); sub.set_path(File.dirname(f)) if File.dirname(f) != '.' && sub.path.nil?
  add_file(sub, app, f, :src)
end
(opt.('--resources') || '').split(',').each { |f| add_file(root, app, f, :res) }
app.build_configurations.each do |c|
  c.build_settings['DEVELOPMENT_TEAM'] = team
  c.build_settings['CODE_SIGN_STYLE'] = 'Manual'
end
if (w = opt.('--widget'))
  unless p.targets.any? { |t| t.name == w }
    ext = p.new_target(:app_extension, w, :ios, '16.1', nil, :swift)
    g = p.main_group.find_subpath(w, true); g.set_source_tree('<group>'); g.set_path(w)
    Dir.glob(File.join(File.dirname(proj_path), w, '*.swift')).each { |s| ext.source_build_phase.add_file_reference(g.new_reference(File.basename(s)), true) }
    # shared Live Activity attributes compiled into both targets
    Dir.glob(File.join(File.dirname(proj_path), 'App', 'LockScreen', '*Attributes.swift')).each do |s|
      ref = root.find_subpath('LockScreen', false)&.files&.find { |f| f.path == File.basename(s) }
      ext.source_build_phase.add_file_reference(ref, true) if ref
    end
    %w[WidgetKit SwiftUI].each { |fw| ext.add_system_framework(fw) }
    ext.build_configurations.each do |c|
      s = c.build_settings
      s['PRODUCT_BUNDLE_IDENTIFIER'] = "#{bundle}.widgets"
      s['PRODUCT_NAME'] = '$(TARGET_NAME)'; s['GENERATE_INFOPLIST_FILE'] = 'NO'; s['APPLICATION_EXTENSION_API_ONLY'] = 'YES'
      s['ASSETCATALOG_COMPILER_GENERATE_SWIFT_ASSET_SYMBOL_EXTENSIONS'] = 'NO'
      s['INFOPLIST_FILE'] = "#{w}/Info.plist"
      s['CODE_SIGN_ENTITLEMENTS'] = "#{w}/Widgets.entitlements" if File.exist?(File.join(File.dirname(proj_path), w, 'Widgets.entitlements'))
      s['DEVELOPMENT_TEAM'] = team; s['CODE_SIGN_STYLE'] = 'Manual'
      s['SWIFT_VERSION'] = '5.0'; s['TARGETED_DEVICE_FAMILY'] = '1,2'; s['SKIP_INSTALL'] = 'YES'
      s['MARKETING_VERSION'] = app.build_configurations.first.build_settings['MARKETING_VERSION']
      s['CURRENT_PROJECT_VERSION'] = app.build_configurations.first.build_settings['CURRENT_PROJECT_VERSION']
      s['LD_RUNPATH_SEARCH_PATHS'] = ['$(inherited)', '@executable_path/Frameworks', '@executable_path/../../Frameworks']
    end
    app.add_dependency(ext)
    embed = app.new_copy_files_build_phase('Embed App Extensions'); embed.symbol_dst_subfolder_spec = :plug_ins
    bf = embed.add_file_reference(ext.product_reference, true); bf.settings = { 'ATTRIBUTES' => ['RemoveHeadersOnCopy'] }
  end
end
# --spm "url|exactVersion|Product": link a remote Swift package product into the App target (e.g. WebRTC for native calls)
if (spm = opt.('--spm'))
  url, ver, prod = spm.split('|')
  pkg = p.root_object.package_references.find { |r| r.respond_to?(:repositoryURL) && r.repositoryURL == url }
  unless pkg
    pkg = p.new(Xcodeproj::Project::Object::XCRemoteSwiftPackageReference)
    pkg.repositoryURL = url
    pkg.requirement = { 'kind' => 'exactVersion', 'version' => ver }
    p.root_object.package_references << pkg
  end
  unless app.package_product_dependencies.any? { |d| d.product_name == prod }
    dep = p.new(Xcodeproj::Project::Object::XCSwiftPackageProductDependency)
    dep.package = pkg
    dep.product_name = prod
    app.package_product_dependencies << dep
    bf = p.new(Xcodeproj::Project::Object::PBXBuildFile)
    bf.product_ref = dep
    app.frameworks_build_phase.files << bf
  end
  puts "spm: #{prod} #{ver} from #{url}"
end
p.save
puts "integrated: #{proj_path}"
