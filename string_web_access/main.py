from dify_plugin import DifyPluginEnv, Plugin

# A fetch of a slow page can take a few minutes, so the plugin process allows up to five.
plugin = Plugin(DifyPluginEnv(MAX_REQUEST_TIMEOUT=300))

if __name__ == "__main__":
    plugin.run()
